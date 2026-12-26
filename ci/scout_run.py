"""python ci/scout_run.py shots|sounds EPISODE_DIR  - finds footage or sounds for a film.txt and writes them, with a review sheet, to out/"""
import json, sys, shutil, re
from pathlib import Path
sys.path.insert(0, "."); from studio import story, scout
what, ep = sys.argv[1], Path("content/episodes/003-dont-launch"); part = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (0, 1); m, S = story.read(ep / "film.txt"); O = Path("out"); O.mkdir(exist_ok=True)
POOL = {"p-hit": "cinematic impact hit", "p-boom": "deep cinematic boom", "p-door slam": "heavy metal door slam reverb", "p-metal": "metal hit reverb", "p-reverse": "reverse cymbal swell", "p-riser": "tension riser", "p-sub": "sub bass drop", "p-glitch": "glitch static burst", "p-tv": "old tv turn off", "p-projector": "film projector running", "p-tape": "cassette tape recorder button", "p-camera": "old camera shutter", "p-fire": "fire whoosh flame", "p-film burn": "fire crackle burning paper", "p-paper": "paper sheet movement", "p-typewriter key": "typewriter keys"}
if what == "shots":
    Q, R = scout.footage(S, part=part); scout.sheet(Q, R, "out/shots"); json.dump({k: [{a: b for a, b in r.items() if a != "_im"} for r in v] for k, v in R.items()}, open("out/shots.json", "w"), indent=0)
else:
    X = list(dict.fromkeys([k["a"][0] for s in S for l in s["lines"] for k in l["marks"] if k["k"] == "x"] + ["distant explosion"]))[part[0]::part[1]]; POOL = dict(list(POOL.items())[part[0]::part[1]]); A = scout.sounds(X, 3); B = scout.sounds(list(POOL.values()), 4); json.dump({"foley": A, "pool": {k: B[v] for k, v in POOL.items()}}, open("out/sounds.json", "w"), indent=0); (O / "s").mkdir(exist_ok=True)
    for q in [z for v in list(A.values()) + list(B.values()) for z in v]:  # the files themselves, so the mix can be made anywhere
        f = scout.T / f"a_{q['id']}.mp3"
        if f.exists(): shutil.copy(f, O / "s" / f.name)
    P = json.loads(Path("assets/pack.json").read_text()) if Path("assets/pack.json").exists() else {}
    for k, v in P.items():  # the person's own sound pack, straight from its Drive folder
        r = scout.get(f"https://drive.usercontent.google.com/download?id={v['id']}&export=download&confirm=t")
        if r is not None and r.ok and len(r.content) > 3000 and b"<html" not in r.content[:200].lower(): (O / "s" / v["file"]).write_bytes(r.content)
        else: print("pack: could not get", k)
