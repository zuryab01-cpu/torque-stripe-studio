"""Makes the film from film.txt + the recorded voice + the chosen footage (picks.json).
python -m studio.film all content/episodes/003-dont-launch         everything, start to finish
plan | picture | sound | join                                      one step only"""
import json, os, sys, re, subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from .config import ROOT, SR, CACHE
FPS = 30


def timeline(ep_dir, work, picks):
    """The complete plan: words, pictures, texts, sounds, moves and shakes."""
    from . import plan, sound; P = plan.angles(plan.build(ep_dir, work), picks.get("shots", {})); M = json.loads((Path(ep_dir) / "media.json").read_text()); seen = set()
    for i, q in enumerate(P["shots"]):
        q["n"] = i; q["start"], q["end"] = round(q["start"], 3), round(q["end"], 3)
        if q["k"] == "p": q["credit"] = M[q["a"][0]]["credit"]
        elif q["k"] == "f": q["credit"] = M[q["a"][0].split("@")[0]]["credit"]
        elif q["k"] in ("s", "old") and q["scene"] not in seen: q["credit"] = "Reconstruction"; seen.add(q["scene"])
        if q.get("burst"): P["sounds"].append(dict(k="x", a=["distant explosion"], start=round(q["start"] + float(q["burst"]), 3)))
    P = sound.assign(P); T = P["texts"]
    for a in T:
        nx = [b["start"] for b in T if b["start"] > a["start"] + .05 and (b["k"] == a["k"] or a["k"] == "t")]; q = [x for x in P["shots"] if x["start"] <= a["start"] + .05][-1]; e = a["start"] + (4.2 if a["k"] == "t" else 3.0)
        if a["k"] == "k": e = min(e, max(q["end"] + (.0 if q["k"] == "black" else 1.2), a["start"] + 1.5))
        a["end"] = round(min([e] + nx[:1]), 3); a["start"] = round(a["start"], 3)
    P["shakes"] = [(round(t, 3), 15) for t, r, _ in sound.cues(P) if r == "bighit"] + [(round(t, 3), 7) for t, r, _ in sound.cues(P) if r == "hit"] + [(round(q["start"] + float(q["burst"]), 3), 26) for q in P["shots"] if q.get("burst")]
    P["shots"] = [{k: v for k, v in q.items() if v not in (None, "")} | ({"clip": {k: q["clip"][k] for k in ("id", "url", "alt", "t", "dur", "page", "maker", "license", "title") if k in q["clip"]}} if q.get("clip") else {}) for q in P["shots"]]; return P


def get(url, to, alt=None):
    from .scout import get as g
    if to.exists() and to.stat().st_size > 20000: return to
    to.parent.mkdir(parents=True, exist_ok=True)
    for u in filter(None, (url, alt)):
        r = g(u, stream=True)
        if r is None or not r.ok: continue
        t = to.with_suffix(".part")
        with open(t, "wb") as f: [f.write(b) for b in r.iter_content(1 << 20)]
        if t.stat().st_size > 20000: t.rename(to); return to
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
    from . import sound, music; import soundfile as sf; D = Path(ep_dir); F = json.loads((D / "sounds.json").read_text()) if (D / "sounds.json").exists() else {"foley": {}, "pool": {}}; M = json.loads((D / "music.json").read_text()); A = CACHE / "sfx"; bad = set(F.get("skip", [])); pool = {}
    file = lambda q: get(q["url"], A / f"a_{q['id']}.mp3") if not (A / f"a_{q['id']}.mp3").exists() else A / f"a_{q['id']}.mp3"
    def sync(f): x = sound.trim(sound.read(f, 8)); e = np.convolve(np.abs(x).max(1)[::48], np.ones(20) / 20, "same"); return round(float(e.argmax()) / 1000, 3) if len(e) else 0
    for k, L in F["pool"].items():
        for i, q in enumerate(z for z in L if z["id"] not in bad): f = file(q); pool[f"{k}-{i + 1}"] = dict(file=f, sync=sync(f))
    pack = ROOT / "assets" / "pack.json"  # the owner's own sound pack, if it is on this machine
    for k, v in (json.loads(pack.read_text()) if pack.exists() else {}).items():
        if (CACHE / "pack" / v["file"]).exists(): pool[k] = dict(file=CACHE / "pack" / v["file"], sync=v["sync"])
    foley = {k: file(next(z for z in L if z["id"] not in bad)) for k, L in F["foley"].items() if any(z["id"] not in bad for z in L)}; mu = {}
    for k, v in M.items(): f = CACHE / "music" / f"m_{k}.ogg"; mu[k] = dict(v, file=f, at=0) if f.exists() else dict(v, file=get(v["url"], CACHE / "music" / (k + Path(v["url"]).suffix)))
    t = next(q for q in P["scenes"] if q["id"] == "title"); x = music.compose(dict(dur=t["end"] + 3, scenes=[dict(start=.5, dur=t["start"], mood="dread", words=[]), dict(start=t["start"] + .5, dur=t["end"] - t["start"] + .6, mood="title", words=[])]), work); sf.write(work / "opening.wav", x, SR); mu["composed dread"] = dict(file=work / "opening.wav", at=0, gain=1)
    miss = sorted({e["a"][0] for e in P["sounds"]} - set(foley)); print("[sound] missing:", miss) if miss else None
    return sound.mix(P, work, sound.Library(pool), foley, mu, recorded(P, ep_dir, S))


def join(picture, work, out):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(picture), "-i", str(work / "mix.wav"), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-shortest", "-movflags", "+faststart", str(out)], check=True); return out


if __name__ == "__main__":
    cmd, ep = sys.argv[1], Path(sys.argv[2]); work = ROOT / "work" / ep.name; work.mkdir(parents=True, exist_ok=True); from . import look; T = ep / "timeline.txt"
    if cmd in ("plan", "all"): T.write_text(json.dumps(timeline(ep, work, json.loads((ep / "picks.json").read_text())), separators=(",", ":")))
    P = json.loads(T.read_text()); S = sources(P, ep) if cmd != "plan" else {}
    if cmd in ("picture", "all"): look.film(P, S, work, work / "picture.mp4", crf=int(os.getenv("CRF", 21)), span=[float(v) for v in os.environ["SPAN"].split(",")] if os.getenv("SPAN") else None); print("picture done")
    if cmd in ("sound", "all"): soundtrack(P, ep, work, S)
    if cmd in ("join", "all"): join(work / "picture.mp4", work, work / "film.mp4"); review(P, work / "film.mp4", work / "check"); print("film done")
