"""Finds stock footage for every mark in film.txt. No key needed (Mixkit). Better with free keys (PIXABAY_API_KEY, PEXELS_API_KEY).
A small picture model (CLIP) looks at frames of each clip, so what is chosen really shows the words."""
import json, os, re, subprocess, sys, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, requests
from .config import CACHE
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131 Safari/537.36"}; T = CACHE / "scout"; T.mkdir(parents=True, exist_ok=True)
STOP = set("a an the of in on at with to and or for from by close up slow motion looking".split())


_t, _page = {}, {}


def get(u, **k):
    """One polite request. Free sites set a speed limit: stay well under it and wait as long as they ask. Never spread one search over many machines."""
    h = u.split("/")[2]; gap = {"mixkit.co": 4, "api.openverse.org": 3.5, "pixabay.com": .7, "commons.wikimedia.org": .6, "upload.wikimedia.org": .25, "images-api.nasa.gov": .15}.get(h, 0)
    for i in range(3):
        if gap: w = _t.get(h, 0) + gap - time.time(); _t[h] = max(time.time(), _t.get(h, 0) + gap); time.sleep(max(0, w))
        try:
            r = requests.get(u, headers={"User-Agent": "documentary-studio/1.0 (film research; python-requests)"} if "wikimedia" in h else {**UA, "Referer": f"https://{h}/"}, timeout=25, **k)
            if r.status_code in (429, 503): print("wait", r.status_code, h, flush=True); time.sleep(min(300, int(r.headers.get("retry-after") or 0) if (r.headers.get("retry-after") or "").isdigit() else 60) + 5); continue
            return r
        except requests.RequestException: time.sleep(2 * (i + 1))
    return None


def page(u):
    if u not in _page: r = get(u); _page[u] = r.text if r is not None and r.ok else ""
    return _page[u]


def mixkit(q, first=True):
    W = [w for w in re.findall(r"[a-z]+", q.lower()) if w not in STOP]; out = {}
    for slug in dict.fromkeys(["-".join(W[:3]), "-".join(W[-2:])] if first else ["-".join(W[:2])]):
        for u, i in re.findall(r'href="(/free-stock-video/[a-z0-9-]+-(\d+)/)"', page(f"https://mixkit.co/free-stock-video/discover/{slug}/")): out.setdefault(i, dict(id=f"mk:{i}", title=re.sub(r"-\d+/$", "", u.split("/")[2]).replace("-", " "), page="https://mixkit.co" + u, small=f"https://assets.mixkit.co/videos/{i}/{i}-360.mp4", url=f"https://assets.mixkit.co/videos/{i}/{i}-720.mp4", maker="Mixkit", license="Mixkit Free License"))
    return list(out.values())


def key(site):
    """A key may sit under the other name. Pixabay keys are digits, a dash and hex. Anything else is a Pexels key. Never print a key."""
    V = [v.strip() for v in (os.getenv("PIXABAY_API_KEY"), os.getenv("PEXELS_API_KEY")) if v and v.strip()]
    return next((v for v in V if bool(re.fullmatch(r"\d+-[0-9a-f]{16,}", v)) == (site == "pixabay")), None)


def pixabay(q):
    k = key("pixabay")
    if not k: return []
    W = [w for w in q.split() if w not in STOP]; H = {}; out = []
    for z in dict.fromkeys((" ".join(W)[:95], " ".join(W[:3]), " ".join(W[:2]))):  # fewer words when many words find nothing
        r = get("https://pixabay.com/api/videos/", params=dict(key=k, q=z, per_page=30, safesearch="true")); [H.setdefault(h["id"], h) for h in (r.json().get("hits", []) if r is not None and r.ok else [])]
        if len(H) >= 8: break
    for h in H.values(): v = h["videos"]; b = v["large"] if v.get("large", {}).get("url") and v["large"]["height"] <= 1100 else v["medium"]; out.append(dict(id=f"pb:{h['id']}", title=h["tags"], page=h["pageURL"], small=v["tiny"]["url"], url=b["url"], maker=h["user"] + " on Pixabay", license="Pixabay Content License"))
    return out


def pexels(q):
    k = key("pexels")
    if not k: return []
    r = requests.get("https://api.pexels.com/videos/search", params=dict(query=q, per_page=25, orientation="landscape"), headers={"Authorization": k}, timeout=40); out = []
    for v in (r.json().get("videos", []) if r.ok else []): F = sorted((f for f in v["video_files"] if f.get("height")), key=lambda f: f["height"]); out.append(dict(id=f"px:{v['id']}", title=v["url"].rstrip("/").split("/")[-1].replace("-", " "), page=v["url"], small=F[0]["link"], url=next((f["link"] for f in F if f["height"] >= 1080), F[-1]["link"]), maker=v["user"]["name"] + " on Pexels", license="Pexels License"))
    return out


def patient(f):
    """The sites that hold the small models sometimes say "too many requests" to GitHub's machines. Wait and ask again, for up to a quarter of an hour."""
    for i in range(8):
        try: return f()
        except Exception as e:
            if i == 7 or not re.search(r"429|too many|rate limit|connection|timed? ?out|50[0234]", str(e), re.I): raise
            print("the model is not there yet, waiting", 30 * (i + 1), "s:", str(e)[:80].replace("\n", " "), flush=True); time.sleep(30 * (i + 1))


_m = None


def clip():
    global _m
    if _m is None: import torch, open_clip; torch.set_num_threads(os.cpu_count()); n, _, pp = patient(lambda: open_clip.create_model_and_transforms("ViT-B-32", pretrained="laion2b_s34b_b79k")); _m = (torch, n.eval(), pp, open_clip.get_tokenizer("ViT-B-32"))
    return _m


def etext(L):
    t, n, _, tk = clip()
    with t.no_grad(): e = n.encode_text(tk(list(L))); return (e / e.norm(dim=-1, keepdim=True)).numpy()


def eimg(L):
    from PIL import Image; t, n, pp, _ = clip()
    with t.no_grad(): e = n.encode_image(t.stack([pp(Image.fromarray(x)) for x in L])); return (e / e.norm(dim=-1, keepdim=True)).numpy()


def frames(c, k=6):
    f = T / (re.sub(r"\W", "_", c["id"]) + ".mp4")
    if not f.exists():
        r = get(c["small"])
        if r is None or not r.ok or len(r.content) < 9000: return None
        f.write_bytes(r.content)
    d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)], capture_output=True, text=True).stdout or 0)
    if d < 2: return None
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-vf", f"fps={k / d:.4f},scale=320:180:force_original_aspect_ratio=increase,crop=320:180", "-frames:v", str(k), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout; n = len(raw) // 172800
    return (np.frombuffer(raw[:n * 172800], np.uint8).reshape(n, 180, 320, 3), d) if n else None


BAD = ["a cartoon or 3d animation", "a vertical phone video", "a smiling person in a bright commercial", "green screen", "text and graphics on screen"]


def footage(S, keep=5, part=(0, 1), Q=None):
    """For each stock mark: the best clips, scored on what is really in the picture."""
    from . import story; Q = Q if Q is not None else [s for s in story.shots(S) if s["k"] in ("s", "old")][part[0]::part[1]]; bad = etext(BAD); out = {}
    slow = ThreadPoolExecutor(1); mk = {s["key"]: slow.submit(mixkit, s["a"][0], True) for s in Q} if os.getenv("KEYED") == "few" else {}
    def find(s):  # KEYED: only the fast sites with a key. KEYED=few: the slow site is asked in the background for the first words only
        L = {}; [L.setdefault(c["id"], c) for n, q in enumerate(s["a"]) for f in ((pixabay, pexels) if os.getenv("KEYED") else (pixabay, pexels, lambda z: mixkit(z, n == 0))) for c in f(q)]
        [L.setdefault(c["id"], c) for c in (mk[s["key"]].result() if mk else [])]
        return list(L.values())
    for s in Q:
        L = find(s)
        if not L: out[s["key"]] = []; continue
        q = etext([f"a video of {a}" for a in s["a"]]); q0 = q[0]; tt = (etext([c["title"] for c in L]) @ q.T).max(1); L = [L[i] for i in np.argsort(-tt)[:14]]
        with ThreadPoolExecutor(8) as ex: F = list(ex.map(frames, L))
        R = []
        for c, f in zip(L, F):
            if f is None: continue
            e = eimg(f[0]); sc = np.maximum(e @ q0, .97 * (e @ q.T).max(1)); pen = np.clip((e @ bad.T).max(1) - sc + .02, 0, 1); lum = f[0].mean((1, 2, 3)) / 255; v = sc - .5 * pen - .03 * np.clip(lum - .55, 0, 1); k = int(v.argmax()); R.append({**c, "score": round(float(v[k]), 4), "t": round((k + .5) * f[1] / len(f[0]), 2), "dur": round(f[1], 1), "lum": round(float(lum[k]), 3), "_im": f[0][k]})
        R.sort(key=lambda r: -r["score"]); ok = []
        for r in R:
            if r["id"].startswith("mk:"):
                if sum(z.get("ok", False) for z in ok) < 2: r["ok"] = free(r)
                if r.get("ok") is False: continue
            ok.append(r)
            if len(ok) >= keep: break
        out[s["key"]] = ok; print(s["key"], s["a"][0][:50], [(r["id"], r["score"]) for r in ok[:3]], flush=True)
    return Q, out


def free(r):
    """Mixkit marks some clips Restricted. Those are never used."""
    h = page(r["page"]); return bool(h) and not ("Restricted License" in re.sub(r"<footer.*", "", h, flags=re.S) and "Stock Video Free License" not in h)


def sheet(Q, R, path, per=24, cols=2, n=5):
    """The review sheet: every spoken phrase with its candidates under it."""
    from PIL import Image, ImageDraw, ImageFont; F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 13); P = []
    for a in range(0, len(Q), per):
        B = Q[a:a + per]; w, h = n * 200 + 8, 113 + 34; I = Image.new("RGB", (w * cols, h * -(-len(B) // cols)), "#111"); D = ImageDraw.Draw(I)
        for i, s in enumerate(B):
            x, y = i % cols * w, i // cols * h; D.text((x + 3, y + 2), f"{s['key']}  {s['say'][:62]}", fill="#fff", font=F); D.text((x + 3, y + 17), s["a"][0][:70], fill="#ffb000", font=F)
            for j, r in enumerate(R.get(s["key"], [])[:n]): I.paste(Image.fromarray(r["_im"]).resize((198, 111)), (x + j * 200, y + 34)); D.text((x + j * 200 + 3, y + 130), f"{j + 1} {r['score']:.2f}", fill="#0f0", font=F)
        p = Path(f"{path}-{a // per + 1}.jpg"); I.save(p, quality=72); P.append(p)
    return P


if __name__ == "__main__" and sys.argv[1] == "keys":  # python -m studio.scout keys: says which free sites answer, never the key
    for n, f in (("Pixabay", pixabay), ("Pexels", pexels)): print(n + ":", f"{len(f('man typing at night'))} clips" if key(n.lower()) else "no key")
    print("Gemini:", "key set" if os.getenv("GEMINI_API_KEY") else "no key"); sys.exit()
if __name__ == "__main__":  # python -m studio.scout EPISODE_DIR OUT_DIR
    from . import story; ep, O = Path(sys.argv[1]), Path(sys.argv[2]); O.mkdir(exist_ok=True); m, S = story.read(ep / "film.txt"); Q, R = footage(S); sheet(Q, R, O / "shots"); (O / "shots.json").write_text(json.dumps({k: [{a: b for a, b in r.items() if a != "_im"} for r in v] for k, v in R.items()}, indent=0))
