"""Free sounds from Mixkit (free licence, no credit needed): one page for each subject, slowly. CLAP, a small sound model, listens to each file and ranks it.
python -m studio.soundbank EPISODE_DIR OUT_DIR"""
import html, json, re, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from . import scout, story
PAGES = "clock wind car phone rain ice fire paper door typewriter radio camera heartbeat explosion train sea underwater water birds crowd party school children footsteps writing rocket space impact boom riser cinematic glitch static transition suspense drum metal thunder office printer table glass engine tape projector night city horror trailer swoosh reverse".split()
POOL = {"p-hit": "cinematic impact hit", "p-boom": "deep cinematic boom", "p-door slam": "heavy metal door slam with echo", "p-metal": "metal hit with reverb", "p-reverse": "reversed swell", "p-riser": "tension riser building up", "p-sub": "deep sub bass drop", "p-glitch": "glitch static burst", "p-tv": "old tv static turning off", "p-projector": "film projector running", "p-tape": "cassette tape recorder button", "p-camera": "old camera shutter", "p-fire": "fire whoosh", "p-film burn": "burning crackle", "p-paper": "paper sheet movement", "p-typewriter key": "typewriter keys", "p-whoosh": "cinematic whoosh passing by", "p-horror": "dark horror hit", "p-drum": "single big drum hit", "p-thunder": "thunder strike"}


def bank(O):
    """Every sound on the subject pages: [{id, title, url, subject}]"""
    B = {}
    for i, s in enumerate(PAGES):
        t = scout.page(f"https://mixkit.co/free-sound-effects/{s}/"); n = 0
        if i == 0: (O / "sample.txt").write_text(re.sub(r"\s+", " ", t)[:60000])
        for m in re.finditer(r"https://assets\.mixkit\.co/[^\"' ]*?/(\d+)/[^\"' ]*?\.mp3", t):
            near = t[max(0, m.start() - 900):m.end() + 1500]; k = m.start() - max(0, m.start() - 900); T = [(abs(q.start() - k), html.unescape(q.group(1)).strip()) for q in re.finditer(r'(?:title"[^>]*>\s*(?:<a[^>]*>\s*)?|name-value="|data-[a-z-]*title[a-z-]*="|aria-label="(?:Play|Download) )([A-Z][^<"]{3,80})', near)]
            if m.group(1) not in B: B[m.group(1)] = dict(id=f"mx{m.group(1)}", title=min(T)[1] if T else "", url=m.group(0), subject=s, maker="Mixkit", license="Mixkit Sound Effects Free License", page=f"https://mixkit.co/free-sound-effects/{s}/"); n += 1
        print(s, n, flush=True)
    return list(B.values())


def find(B, names, keep=3, look=9):
    import torch; from transformers import ClapModel, ClapProcessor; m = ClapModel.from_pretrained("laion/clap-htsat-unfused").eval(); pr = ClapProcessor.from_pretrained("laion/clap-htsat-unfused"); W = lambda s: {re.sub(r"(ing|es|s)$", "", w) for w in re.findall(r"[a-z]+", s.lower())}
    def vec(T):
        with torch.no_grad(): v = m.get_text_features(**pr(text=T, return_tensors="pt", padding=True)); return (v / v.norm(dim=-1, keepdim=True)).numpy()
    tv = np.concatenate([vec([f"the sound of {b['title']}" for b in B[i:i + 64]]) for i in range(0, len(B), 64)]); av = {}; out = {}
    def load(b):
        f = scout.T / f"a_{b['id']}.mp3"
        if not f.exists():
            r = scout.get(b["url"])
            if r is None or not r.ok: return None
            f.write_bytes(r.content)
        raw = subprocess.run(["ffmpeg", "-v", "error", "-t", "10", "-i", str(f), "-ac", "1", "-ar", "48000", "-f", "f32le", "-"], capture_output=True).stdout; return np.frombuffer(raw, np.float32)
    for q in names:
        qv = vec([f"the sound of {q}"])[0]; s = tv @ qv + np.array([.12 * len(W(q) & W(b["title"] + " " + b["subject"])) for b in B]); L = [B[i] for i in np.argsort(-s)[:look]]; R = []
        with ThreadPoolExecutor(4) as ex: X = list(ex.map(load, L))
        for b, x in zip(L, X):
            if x is None or len(x) < 6000: continue
            if b["id"] not in av:
                with torch.no_grad(): v = m.get_audio_features(**pr(audios=[x], sampling_rate=48000, return_tensors="pt")); av[b["id"]] = (v / v.norm(dim=-1, keepdim=True)).numpy()[0]
            R.append(dict(b, sec=round(len(x) / 48000, 1), score=round(float(av[b["id"]] @ qv) + .05 * len(W(q) & W(b["title"])), 3)))
        R.sort(key=lambda r: -r["score"]); out[q] = R[:keep]; print(f"{q}: " + " | ".join(f"{r['title']} {r['sec']}s {r['score']}" for r in R[:keep]), flush=True)
    return out


if __name__ == "__main__":
    ep, O = Path(sys.argv[1]), Path(sys.argv[2]); (O / "s").mkdir(parents=True, exist_ok=True); m, S = story.read(ep / "film.txt"); X = list(dict.fromkeys([k["a"][0] for s in S for l in s["lines"] for k in l["marks"] if k["k"] == "x"] + ["distant explosion"])); B = bank(O); print(len(B), "sounds", B[:3])
    A = find(B, X, 3); P = find(B, list(POOL.values()), 7, 14); lic = re.sub(r"<[^>]+>", " ", scout.page("https://mixkit.co/license/")); i = lic.find("Sound Effects Free License"); print("LICENCE", re.sub(r"\s+", " ", lic[i:i + 2500])); json.dump({"foley": A, "pool": {k: P[v] for k, v in POOL.items()}}, open(O / "sounds.txt", "w"), indent=0)
    for z in {z["id"]: z for v in [*A.values(), *P.values()] for z in v}.values(): shutil.copy(scout.T / f"a_{z['id']}.mp3", O / "s")
