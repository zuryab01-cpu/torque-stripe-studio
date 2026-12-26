"""Finds stock footage and sounds for every mark in film.txt. No key needed (Mixkit, Openverse). Better with free keys (PIXABAY_API_KEY, PEXELS_API_KEY).
A small picture model (CLIP) looks at frames of each clip and a small sound model (CLAP) listens to each sound, so what is chosen really shows and sounds like the words."""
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
    h = u.split("/")[2]; gap = {"mixkit.co": 4, "api.openverse.org": 3.5}.get(h, 0)
    for i in range(3):
        if gap: w = _t.get(h, 0) + gap - time.time(); _t[h] = max(time.time(), _t.get(h, 0) + gap); time.sleep(max(0, w))
        try:
            r = requests.get(u, headers=UA, timeout=25, **k)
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


def pixabay(q):
    k = os.getenv("PIXABAY_API_KEY")
    if not k: return []
    r = get("https://pixabay.com/api/videos/", params=dict(key=k, q=" ".join([w for w in q.split() if w not in STOP])[:95], per_page=30, safesearch="true")); out = []
    for h in (r.json().get("hits", []) if r is not None and r.ok else []): v = h["videos"]; b = v["large"] if v.get("large", {}).get("url") and v["large"]["height"] <= 1100 else v["medium"]; out.append(dict(id=f"pb:{h['id']}", title=h["tags"], page=h["pageURL"], small=v["tiny"]["url"], url=b["url"], maker=h["user"] + " on Pixabay", license="Pixabay Content License"))
    return out


def pexels(q):
    k = os.getenv("PEXELS_API_KEY")
    if not k: return []
    r = requests.get("https://api.pexels.com/videos/search", params=dict(query=q, per_page=25, orientation="landscape"), headers={"Authorization": k}, timeout=40); out = []
    for v in (r.json().get("videos", []) if r.ok else []): F = sorted((f for f in v["video_files"] if f.get("height")), key=lambda f: f["height"]); out.append(dict(id=f"px:{v['id']}", title=v["url"].rstrip("/").split("/")[-1].replace("-", " "), page=v["url"], small=F[0]["link"], url=next((f["link"] for f in F if f["height"] >= 1080), F[-1]["link"]), maker=v["user"]["name"] + " on Pexels", license="Pexels License"))
    return out


_m = None


def clip():
    global _m
    if _m is None: import torch, open_clip; torch.set_num_threads(os.cpu_count()); n, _, pp = open_clip.create_model_and_transforms("ViT-B-32", pretrained="laion2b_s34b_b79k"); _m = (torch, n.eval(), pp, open_clip.get_tokenizer("ViT-B-32"))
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


def footage(S, keep=5, part=(0, 1)):
    """For each stock mark: the best clips, scored on what is really in the picture."""
    from . import story; Q = [s for s in story.shots(S) if s["k"] in ("s", "old")][part[0]::part[1]]; bad = etext(BAD); out = {}
    def find(s): L = {}; [L.setdefault(c["id"], c) for n, q in enumerate(s["a"]) for f in (pixabay, pexels, lambda z: mixkit(z, n == 0)) for c in f(q)]; return list(L.values())
    for s in Q:
        L = find(s)
        if not L: out[s["key"]] = []; continue
        q = etext([f"a video of {a}" for a in s["a"]]); q0 = q[0]; tt = (etext([c["title"] for c in L]) @ q.T).max(1); L = [L[i] for i in np.argsort(-tt)[:14]]
        with ThreadPoolExecutor(8) as ex: F = list(ex.map(frames, L))
        R = []
        for c, f in zip(L, F):
            if f is None: continue
            e = eimg(f[0]); sc = np.maximum(e @ q0, .97 * (e @ q.T).max(1)); pen = np.clip((e @ bad.T).max(1) - sc + .02, 0, 1); lum = f[0].mean((1, 2, 3)) / 255; v = sc - .5 * pen - .03 * np.clip(lum - .55, 0, 1); k = int(v.argmax()); R.append({**c, "score": round(float(v[k]), 4), "t": round((k + .5) * f[1] / len(f[0]), 2), "dur": round(f[1], 1), "_im": f[0][k]})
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


def sheet(Q, R, path, per=24, cols=3, n=3):
    """The review sheet: every spoken phrase with its candidates under it."""
    from PIL import Image, ImageDraw, ImageFont; F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 13); P = []
    for a in range(0, len(Q), per):
        B = Q[a:a + per]; w, h = n * 200 + 8, 113 + 34; I = Image.new("RGB", (w * cols, h * -(-len(B) // cols)), "#111"); D = ImageDraw.Draw(I)
        for i, s in enumerate(B):
            x, y = i % cols * w, i // cols * h; D.text((x + 3, y + 2), f"{s['key']}  {s['say'][:62]}", fill="#fff", font=F); D.text((x + 3, y + 17), s["a"][0][:70], fill="#ffb000", font=F)
            for j, r in enumerate(R.get(s["key"], [])[:n]): I.paste(Image.fromarray(r["_im"]).resize((198, 111)), (x + j * 200, y + 34)); D.text((x + j * 200 + 3, y + 130), f"{j + 1} {r['score']:.2f}", fill="#0f0", font=F)
        p = Path(f"{path}-{a // per + 1}.jpg"); I.save(p, quality=72); P.append(p)
    return P


def sounds(names, keep=4):
    """Openverse holds Freesound's library. Only CC0 and CC BY. CLAP listens and ranks."""
    import torch; from transformers import ClapModel, ClapProcessor; m = ClapModel.from_pretrained("laion/clap-htsat-unfused").eval(); pr = ClapProcessor.from_pretrained("laion/clap-htsat-unfused"); out = {}
    for q in names:
        L = {}
        for qq in dict.fromkeys([q, " ".join(q.split()[-2:]), " ".join(q.split()[:2])]):
            r = get("https://api.openverse.org/v1/audio/", params=dict(q=qq, license="cc0,by", page_size=20, source="freesound"))
            for h in (r.json().get("results", []) if r is not None and r.ok else []):
                if 300 < (h.get("duration") or 0) < 90000: L.setdefault(h["id"], h)
            if len(L) >= 5: break
        A, M = [], []
        for h in list(L.values())[:10]:
            f = T / f"a_{h['id']}.mp3"
            if not f.exists():
                r = get(h["url"])
                if r is None or not r.ok: continue
                f.write_bytes(r.content)
            raw = subprocess.run(["ffmpeg", "-v", "error", "-t", "10", "-i", str(f), "-ac", "1", "-ar", "48000", "-f", "f32le", "-"], capture_output=True).stdout; x = np.frombuffer(raw, np.float32)
            if len(x) > 9000: A.append(x); M.append((h, f))
        if not A: out[q] = []; print("no sound for", q); continue
        with torch.no_grad(): i = pr(text=[f"the sound of {q}"], audios=A, sampling_rate=48000, return_tensors="pt", padding=True); s = m(**i).logits_per_audio[:, 0].numpy()
        o = np.argsort(-s)[:keep]; out[q] = [dict(id=M[k][0]["id"], title=M[k][0]["title"], maker=M[k][0].get("creator"), license=(M[k][0]["license"] + " " + (M[k][0].get("license_version") or "")).upper(), page=M[k][0]["foreign_landing_url"], url=M[k][0]["url"], sec=round(M[k][0]["duration"] / 1000, 1), score=round(float(s[k]), 2)) for k in o]; print("sfx", q, [(z["title"][:30], z["sec"], z["score"]) for z in out[q][:2]], flush=True)
    return out
