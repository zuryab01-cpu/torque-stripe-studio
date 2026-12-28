"""Real old film for the reconstructions: public-domain American films from the Internet Archive (Prelinger and US government films).
A picture model looks at every second of every film and finds the moment that shows what the sentence says.
python -m studio.archive EPISODE_DIR OUT_DIR [minutes]"""
import json, re, subprocess, sys, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from . import scout, story
TOPIC = {"prelinger": ["telephone", "office", "secretary", "supervisor", "management", "typing", "engineer", "driver", "letters", "post office", "school", "teacher", "father", "old age", "radio", "cold", "party", "church", "teletype", "factory", "railroad", "meeting", "salesman", "library", "canning"], "FedFlix": ["telephone", "office", "management", "engineering", "school", "driving", "winter", "supervisor", "elderly"]}
BAD = ["a title card with text", "a cartoon", "a map or diagram", "a black screen", "a blurry picture"]


def search(per=3):
    """Films marked as public domain, most watched first: {id: title}"""
    F = {}
    for c, T in TOPIC.items():
        for t in T:
            r = scout.get("https://archive.org/advancedsearch.php?" + urllib.parse.urlencode([("q", f'collection:{c} AND mediatype:movies AND (title:"{t}" OR subject:"{t}")'), ("fl[]", "identifier"), ("fl[]", "title"), ("fl[]", "licenseurl"), ("sort[]", "downloads desc"), ("rows", 14), ("output", "json")])); n = 0
            for d in (r.json()["response"]["docs"] if r is not None and r.ok else []):
                if d["identifier"] in F or not (c == "FedFlix" or "publicdomain" in str(d.get("licenseurl", ""))): continue
                F[d["identifier"]] = d.get("title", ""); n += 1
                if n >= per: break
            time.sleep(1)
    return F


def fetch(i):
    r = scout.get(f"https://archive.org/metadata/{i}"); J = r.json() if r is not None and r.ok else {}; V = [f for f in J.get("files", []) if f["name"].lower().endswith(".mp4") and "512kb" not in f["name"].lower() and 5e6 < int(f.get("size", 0)) < 2.2e8]
    if not V: return None
    v = min(V, key=lambda f: abs(int(f["size"]) - 6e7)); u = f"https://archive.org/download/{i}/{urllib.parse.quote(v['name'])}"; p = scout.T / f"ia_{re.sub(r'[^A-Za-z0-9]', '_', i)}.mp4"
    if not p.exists():
        r = scout.get(u, stream=True)
        if r is None or not r.ok: return None
        with open(p, "wb") as f: [f.write(b) for b in r.iter_content(1 << 20)]
    return p, u


def look(p, most=1500):
    """(one picture code per second, cut-free stretches)"""
    import torch; m = scout.clip()[1]; small = p.with_suffix(".cut"); x = subprocess.run(["ffmpeg", "-v", "error", "-y", "-t", str(most), "-i", str(p), "-filter_complex", "[0:v]split[a][b];[a]fps=1,scale=256:224,crop=224:224,format=rgb24[c];[b]fps=5,scale=48:36,format=gray[d]", "-map", "[c]", "-f", "rawvideo", "-", "-map", "[d]", "-f", "rawvideo", str(small)], capture_output=True).stdout; X = np.frombuffer(x[:len(x) // 150528 * 150528], np.uint8).reshape(-1, 224, 224, 3); g = np.fromfile(small, np.uint8); small.unlink(); g = g[:len(g) // 1728 * 1728].reshape(-1, 1728).astype(np.int16)
    if len(X) < 20: return None
    mu, sd = torch.tensor([.4815, .4578, .4082]).view(1, 3, 1, 1), torch.tensor([.2686, .2613, .2758]).view(1, 3, 1, 1); E = []
    with torch.no_grad():
        for k in range(0, len(X), 64): v = m.encode_image((torch.from_numpy(X[k:k + 64].copy()).permute(0, 3, 1, 2).float() / 255 - mu) / sd); E.append((v / v.norm(dim=-1, keepdim=True)).numpy())
    d = np.abs(np.diff(g, axis=0)).mean(1); cuts = [0.0] + [(k + 1) / 5 for k in np.where(d > 20)[0]] + [len(g) / 5]; c = X[:, ::16, ::16].astype(int); bw = float(np.abs(c[..., 0] - c[..., 2]).mean()) < 7
    return np.concatenate(E), [(a + .15, b - .25) for a, b in zip(cuts, cuts[1:]) if b - a > 2.6], bw


def moments(F, Q, keep=4):
    """For each phrase the best stretches of film, never two from the same stretch."""
    bad = scout.etext([f"a photo of {b}" for b in BAD]); out = {}
    for s in Q:
        q = scout.etext([f"a video of {a}" for a in s["a"]]); R = []
        for i, f in F.items():
            S = np.maximum(f["E"] @ q[0], .97 * (f["E"] @ q.T).max(1)); B = (f["E"] @ bad.T).max(1); S = S - .5 * np.clip(B - S + .02, 0, 1); best = []
            for a, b in f["cuts"]:
                k = np.arange(int(np.ceil(a)), min(len(S), int(b) + 1))
                if not len(k): continue
                w = min(4, len(k)); v = np.convolve(S[k], np.ones(w) / w, "valid"); j = int(v.argmax()); t = max(a, float(k[j]) - .5) if len(k) > 4 else a; best.append((float(v[j]) + (0 if b - a > 3.4 else -.012), round(t, 2), round(b - t, 2)))
            best.sort(reverse=True); R += [dict(id=f"ia:{i}", score=round(z[0], 4), t=z[1], len=z[2], bw=f["bw"], title=f["title"], url=f["url"], page=f"https://archive.org/details/{i}", license="Public domain") for z in best[:2]]
        R.sort(key=lambda r: -r["score"]); out[s["key"]] = R[:keep]; print(s["key"], s["a"][0][:46], [(r["id"][3:25], r["t"], r["score"]) for r in R[:keep]], flush=True)
    return out


def still(r, file):
    """The picture of one moment, small."""
    x = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(r["t"] + min(1.5, r["len"] / 2)), "-i", str(file), "-frames:v", "1", "-vf", "scale=320:180:force_original_aspect_ratio=increase,crop=320:180", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    r["_im"] = np.frombuffer(x[:172800], np.uint8).reshape(180, 320, 3) if len(x) >= 172800 else np.zeros((180, 320, 3), np.uint8); r["lum"] = round(float(r["_im"].mean()) / 255, 3)


def hunt(Q, minutes=40):
    """Looks through the old films for every phrase of Q: {key: [moments]}. What was seen once is remembered (KEEP), so the next film finds it at once."""
    from .config import CACHE; end = time.time() + 60 * minutes; K = CACHE / "oldfilms"; K.mkdir(exist_ok=True); F = {}; L = search(5); print(len(L), "films", flush=True); name = lambda i: K / (re.sub(r"[^A-Za-z0-9_.-]", "_", i) + ".npz")
    for f in K.glob("*.npz"): z = np.load(f, allow_pickle=False); F[str(z["id"])] = dict(E=z["E"].astype(np.float32), cuts=[tuple(c) for c in z["cuts"].tolist()], bw=bool(z["bw"]), title=str(z["title"]), url=str(z["url"]))
    print(len(F), "films remembered", flush=True); ids = [i for i in L if i not in F]
    with ThreadPoolExecutor(3) as ex:
        for i, g in zip(ids, ex.map(lambda i: fetch(i) if time.time() < end else None, ids)):
            if g is None: continue
            z = look(g[0]); g[0].unlink(missing_ok=True)
            if z: F[i] = dict(E=z[0], cuts=z[1], bw=z[2], title=L[i], url=g[1]); np.savez_compressed(name(i), id=i, E=z[0].astype(np.float16), cuts=np.array(z[1]).reshape(-1, 2), bw=z[2], title=L[i], url=g[1]); print("film", len(F), i[:40], L[i][:50], len(z[0]), "s", len(z[1]), "shots", "bw" if z[2] else "colour", flush=True)
    R = moments(F, Q)
    with ThreadPoolExecutor(6) as ex: list(ex.map(lambda r: still(r, r["url"]), [r for v in R.values() for r in v]))
    return R


if __name__ == "__main__":
    ep, O = Path(sys.argv[1]), Path(sys.argv[2]); O.mkdir(exist_ok=True); m, S = story.read(ep / "film.txt"); Q = [s for s in story.shots(S) if s["k"] in ("s", "old")]; R = hunt(Q, float(sys.argv[3] if len(sys.argv) > 3 else 40))
    scout.sheet(Q, R, O / "old", per=22, cols=2, n=4); (O / "old.txt").write_text(json.dumps({k: [{a: b for a, b in r.items() if a != "_im"} for r in v] for k, v in R.items()}))
