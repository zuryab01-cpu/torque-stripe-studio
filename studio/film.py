"""Makes the film from film.txt + the recorded voice + the chosen footage (picks.json).
python -m studio.film all content/episodes/003-dont-launch         everything, start to finish
script                                                              only for "voice: Vincent": the text to record by hand
voice | plan | picture | sound | join                              one step only"""
import json, os, sys, re, subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from .config import ROOT, SR, CACHE
FPS = 30


def timeline(ep_dir, work, picks):
    """The complete plan: words, pictures, texts, sounds, moves and shakes."""
    from . import plan, sound; P = plan.angles(plan.build(ep_dir, work), picks.get("shots", {})); M = json.loads((Path(ep_dir) / "media.json").read_text())
    for i, q in enumerate(P["shots"]):
        q["n"] = i; q["start"], q["end"] = round(q["start"], 3), round(q["end"], 3)
        if q["k"] == "p": q["credit"] = M[q["a"][0]]["credit"]
        elif q["k"] == "f": q["credit"] = M[q["a"][0].split("@")[0]]["credit"]
        elif q["k"] in ("s", "old"): q["credit"] = "Archive film" if (q.get("clip") or {}).get("id", "").startswith("ia:") else "Reconstruction"
        if q.get("burst"): P["sounds"].append(dict(k="x", a=["distant explosion"], start=round(q["start"] + float(q["burst"]), 3)))
    P = sound.assign(P); T = P["texts"]
    for a in T:
        nx = [b["start"] for b in T if b["start"] > a["start"] + .05 and (b["k"] == a["k"] or a["k"] == "t")]; q = [x for x in P["shots"] if x["start"] <= a["start"] + .05][-1]; e = a["start"] + (4.2 if a["k"] == "t" else 3.0)
        if a["k"] == "k": e = min(e, max(q["end"] + (.0 if q["k"] == "black" else 1.2), a["start"] + 1.5))
        a["end"] = round(min([e] + nx[:1]), 3); a["start"] = round(a["start"], 3)
    P["shakes"] = [(round(t, 3), 15) for t, r, _ in sound.cues(P) if r == "bighit"] + [(round(t, 3), 7) for t, r, _ in sound.cues(P) if r == "hit"] + [(round(q["start"] + float(q["burst"]), 3), 26) for q in P["shots"] if q.get("burst")]
    P["shots"] = [{k: v for k, v in q.items() if v not in (None, "")} | ({"clip": {k: q["clip"][k] for k in ("id", "url", "alt", "t", "dur", "page", "maker", "license", "title") if k in q["clip"]}} if q.get("clip") else {}) for q in P["shots"]]; return P


def cutlist(P):
    """The finished cut as a short readable list. GitHub needs only this and film.txt to draw the picture; the voice can stay at home."""
    L = [f"dur {P['dur']}"] + [f"scene {s['id']} {s['start']:.2f} {s['end']:.2f}" for s in P["scenes"]]
    for q in P["shots"]: c = q.get("clip"); L.append(f"{q.get('m', q['k'])} {q['start']:g} {q['end']:g} {q.get('tr') or '-'} {q.get('sub') or 0}" + (f" {c['id']} {c['t']:g} {c['dur']:g}" if c else ""))
    L += [f"text {q['m']} {q['start']:g} {q['end']:g}" for q in P["texts"]] + ["shake " + " ".join(f"{t:g}/{a}" for t, a in P["shakes"])]; return "\n".join(L) + "\n"


def uncut(ep_dir):
    """film.txt + cut.txt = the plan the picture is drawn from."""
    from . import plan, story; D = Path(ep_dir); meta, S = story.read(D / "film.txt"); story.shots(S); M = json.loads((D / "media.json").read_text()); by = {s["id"]: s for s in S}; K = [(s["id"], m) for s in S for l in s["lines"] for m in l["marks"]]; C = json.loads((D / "picks.json").read_text()).get("clips", {}) if (D / "picks.json").exists() else {}; P = dict(meta=meta, scenes=[], shots=[], texts=[], sounds=[], words=[], shakes=[])
    L = (D / "cut.txt").read_text().splitlines(); fix = {tuple(q.split()[:2]): q for q in (D / "fix.txt").read_text().splitlines() if q.strip()} if (D / "fix.txt").exists() else {}  # fix.txt: corrected lines after the check
    for ln in L:
        ln = fix.get(tuple(ln.split()[:2]), ln); w = ln.split()
        if not w: continue
        if w[0] == "dur": P["dur"] = float(w[1])
        elif w[0] == "scene": P["scenes"].append(dict(id=w[1], start=float(w[2]), end=float(w[3]), feel=by[w[1]].get("feel"), music=by[w[1]].get("music")))
        elif w[0] == "shake": P["shakes"] = [(float(a), int(b)) for a, b in (z.split("/") for z in w[1:])]
        elif w[0] == "text": s, m = K[int(w[1])]; P["texts"].append(dict(plan.entry(m, m["k"], s)[0], start=float(w[2]), end=float(w[3])))
        else:
            if w[0] == "title": e = dict(k="title", a=[by["title"]["text"], by["title"].get("sub", "")], key="title", scene="title")
            elif w[0] == "end": e = dict(k="end", a=[by["end"].get("next", "")], key="end", scene="end")
            else: s, m = K[int(w[0])]; e = plan.entry(m, m["k"], s)[0]; e["key"] = m.get("key", w[0])
            e.update(start=float(w[1]), end=float(w[2]), tr=None if w[3] == "-" else w[3], sub=int(w[4]), n=len(P["shots"]))
            if len(w) > 5: i = w[5].split(":")[1]; e["clip"] = dict(id=w[5], t=float(w[6]), dur=float(w[7]), url=C.get(w[5]) or f"https://assets.mixkit.co/videos/{i}/{i}-720.mp4")
            if e["k"] in ("p", "f"): e["credit"] = M[e["a"][0].split("@")[0]]["credit"]
            elif e["k"] in ("s", "old"): e["credit"] = "Archive film" if (e.get("clip") or {}).get("id", "").startswith("ia:") else "Reconstruction"
            P["shots"].append({k: v for k, v in e.items() if v not in (None, "")})
    return P


def get(url, to, alt=None, least=20000):
    from .scout import get as g
    if to.exists() and to.stat().st_size > least: return to
    to.parent.mkdir(parents=True, exist_ok=True)
    for u in filter(None, (url, alt)):
        r = g(u, stream=True)
        if r is None or not r.ok: continue
        t = to.with_suffix(".part")
        with open(t, "wb") as f: [f.write(b) for b in r.iter_content(1 << 20)]
        if t.stat().st_size > least: t.rename(to); return to
    raise SystemExit(f"could not download {url}")


def sources(P, ep_dir):
    """Downloads every clip, photo and film once. Returns {id: file}."""
    from .real import fetch; M = json.loads((Path(ep_dir) / "media.json").read_text()); S = {}; J = []
    for q in P["shots"]:
        if q.get("clip"): J.append(("c", q["clip"]["id"], q["clip"]))
        elif q["k"] == "p": J.append(("m", q["a"][0], M[q["a"][0]]))
        elif q["k"] == "f": i = q["a"][0].split("@")[0]; J.append(("m", i, M[i]))
        elif q["k"] == "cards": J += [("m", i, M[i]) for i in q["a"][0].split()]
    J = list({j[1]: j for j in J}.values()); one = lambda j: (j[1], str(fetch(dict(j[2], id=j[1]), None) if j[0] == "m" else get(j[2]["url"], CACHE / "stock" / (re.sub(r"\W", "_", j[1]) + ".mp4"), j[2].get("alt"))))
    with ThreadPoolExecutor(6) as ex: S = dict(ex.map(one, J))
    print(f"[film] {len(S)} sources ready", flush=True); return S


def review(P, film, out, per=40, cols=5, w=384):
    """The honest check: every picture of the finished film with the words that are spoken over it."""
    import cv2; from PIL import Image, ImageDraw, ImageFont; c = cv2.VideoCapture(str(film)); F = ImageFont.truetype(str(ROOT / "assets" / "fonts" / "Jost.ttf"), 15); R = []; h = w * 9 // 16
    for a in range(0, len(P["shots"]), per):
        B = P["shots"][a:a + per]; I = Image.new("RGB", (w * cols, (h + 38) * -(-len(B) // cols)), "#fff"); D = ImageDraw.Draw(I)
        for i, q in enumerate(B):
            c.set(0, 1000 * (q["start"] + (q["end"] - q["start"]) * .6)); ok, im = c.read(); x, y = i % cols * w, i // cols * (h + 38)
            if ok: I.paste(Image.fromarray(cv2.resize(im, (w - 3, h))[..., ::-1]), (x, y))
            s = " ".join(z["w"] for z in P["words"] if q["start"] - .05 <= z["t"] < q["end"] - .05); D.text((x + 3, y + h + 1), f"{q['key']} {q['start']:.0f}s {q.get('tr') or 'cut'}", fill="#a40", font=F); D.text((x + 3, y + h + 18), s[:54], fill="#000", font=F)
        p = Path(f"{out}-{a // per + 1}.jpg"); I.save(p, quality=74); R.append(p)
    return R


def recorded(P, ep_dir, S):
    """The real recording under its own pictures: 'sound 318.5' or 'sound 378.55 at 7.3' in film.txt."""
    out = []
    for q in P["shots"]:
        if not q.get("sound"): continue
        t, _, at = q["sound"].partition(" at "); at = float(at or 0); d = q["end"] - q["start"] - at - .15; src = S[q["a"][0].split("@")[0]]
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", t, "-t", f"{d:.2f}", "-i", src, "-vn", "-af", "highpass=f=140,lowpass=f=4200,afftdn=nf=-28,acompressor=threshold=-24dB:ratio=4:attack=5:release=120:makeup=4", "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"], capture_output=True, check=True).stdout; x = np.frombuffer(raw, np.float32).copy(); x *= 10 ** (-20 / 20) / (np.sqrt((x ** 2).mean()) + 1e-9); k = int(.06 * SR); x[:k] *= np.linspace(0, 1, k); x[-k:] *= np.linspace(1, 0, k); out.append((q["start"] + at, np.clip(x, -.95, .95)))
    return out


def soundtrack(P, ep_dir, work, S):
    """Voice, places, effects, real recordings and music. sounds.json and music.json say which files."""
    from . import sound, music; import soundfile as sf; D = Path(ep_dir); F = json.loads((D / "sounds.json").read_text()) if (D / "sounds.json").exists() else {"foley": {}, "pool": {}}; Z = D / "music.json"; M = {**json.loads((ROOT / "content" / "music.json").read_text()), **(json.loads(Z.read_text()) if Z.exists() else {})}; M = {k: v for k, v in M.items() if k in {s.get("music") for s in P["scenes"]}}; A = CACHE / "sfx"; kit = {q["id"]: q["file"] for q in json.loads((sound.KIT / "sounds.json").read_text())["sounds"]}; pool = {}
    file = lambda q: get(q["url"], A / f"a_{q['id']}.mp3", least=1500) if not (A / f"a_{q['id']}.mp3").exists() else A / f"a_{q['id']}.mp3"
    def sync(f): x = sound.trim(sound.read(f, 11)); e = np.convolve(np.abs(x).max(1)[::48], np.ones(20) / 20, "same"); return round(float(e.argmax()) / 1000, 3) if len(e) else 0
    for k, L in F["pool"].items():
        for i, q in enumerate(L): f = file(q); pool[f"{k}-{i + 1}"] = dict(file=f, sync=sync(f))
    pack = ROOT / "assets" / "pack.json"  # the owner's own sound pack, if it is on this machine
    for k, v in (json.loads(pack.read_text()) if pack.exists() else {}).items():
        if (CACHE / "pack" / v["file"]).exists(): pool[k] = dict(file=CACHE / "pack" / v["file"], sync=v["sync"])
    foley = {k: (sound.KIT / kit[z["kit"]] if z.get("kit") else file(z), z.get("lp")) for k, z in F["foley"].items()}; mu = {}
    for k, v in M.items(): f = CACHE / "music" / (v.get("file") or f"m_{k}.ogg"); mu[k] = dict(v, file=f, at=v.get("at", 0) if v.get("file") else 0) if f.exists() else dict(v, file=get(v["url"], CACHE / "music" / (k + Path(v["url"]).suffix))) if v.get("url") else sys.exit(f"STOPPED: the music file {f.name} is not in the private draft release \"music\".")
    t = next(q for q in P["scenes"] if q["id"] == "title"); x = music.compose(dict(dur=t["end"] + 3, scenes=[dict(start=.5, dur=t["start"], mood="dread", words=[]), dict(start=t["start"] + .5, dur=t["end"] - t["start"] + .6, mood="title", words=[])]), work); sf.write(work / "opening.wav", x, SR); mu["composed dread"] = dict(file=work / "opening.wav", at=0, gain=1)
    miss = sorted({e["a"][0] for e in P["sounds"]} - set(foley)); print("[sound] missing:", miss) if miss else None
    return sound.mix(P, work, sound.Library(pool), foley, mu, recorded(P, ep_dir, S))


def join(picture, work, out):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(picture), "-i", str(work / "mix.wav"), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-shortest", "-movflags", "+faststart", str(out)], check=True); return out


if __name__ == "__main__":
    cmd, ep = sys.argv[1], Path(sys.argv[2]); work = ROOT / "work" / ep.name; work.mkdir(parents=True, exist_ok=True); from . import look; T = work / "plan.json"
    if cmd == "script": from . import voice; voice.script(ep, work / "record"); sys.exit()
    if cmd == "voice" or (cmd == "all" and (not (ep / "voice" / "takes.json").exists() or any(not (ep / "voice" / q["file"]).exists() for q in json.loads((ep / "voice" / "takes.json").read_text())))): from . import voice; voice.takes(ep)
    if cmd == "voice": sys.exit()
    if cmd in ("plan", "all"): P = timeline(ep, work, json.loads((ep / "picks.json").read_text())); T.write_text(json.dumps(P)); (ep / "cut.txt").write_text(cutlist(P))
    P = json.loads(T.read_text()) if T.exists() else uncut(ep); S = sources(P, ep) if cmd != "plan" and (cmd != "sound" or any(q.get("sound") for q in P["shots"])) else {}
    if cmd in ("picture", "all"): from . import photo; photo.model(); look.film(P, S, work, work / "picture.mp4", crf=int(os.getenv("CRF", 21)), span=[float(v) for v in os.environ["SPAN"].split(",")] if os.getenv("SPAN") else None); review(P, work / "picture.mp4", work / "check"); print("picture done")
    if cmd in ("sound", "all"): soundtrack(P, ep, work, S)
    if cmd in ("join", "all"): join(work / "picture.mp4", work, work / "film.mp4"); print("film done")
