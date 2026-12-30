"""Places real footage. Every clip in the script names a source from media.json (with its licence) and the word it starts on.
{"p":"51L-10147","m":"in","on":"icicles"}  a photo, moved in 3D        {"f":"51L","t":181,"on":"ice"}  seconds from a film"""
import json, subprocess, threading, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from .config import CACHE, SR
from .music import when
from . import photo

# old video: trim the messy edges, calm the noise and the purple cast, keep the period look
VHS = "crop=iw-20:ih-22:8:6,format=yuv444p,gblur=sigma=5:sigmaV=2:planes=6,hqdn3d=2:5:5:8,eq=saturation=0.5:contrast=1.05:gamma=1.0,hue=h=-6,colorbalance=rm=0.03:gm=-0.01:bm=-0.03:gs=-0.02:bs=0.01:rh=0.02:gh=-0.01:bh=-0.02"


LINE = {}
def fetch(m, work):
    """Where the source is on this machine: a local copy if there is one, else download once."""
    for l in (m.get("local"), m["url"]):
        if l and Path(l).exists(): return Path(l)
    import requests
    p = CACHE / "media" / (m["id"].replace("/", "_") + Path(m["url"].split("?")[0]).suffix.lower()); p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists():
        print("[real] downloading", m["id"]); t = p.with_suffix(".part")
        for i in range(8):  # one site at a time, and when it says "too many requests", wait as long as it asks
            with LINE.setdefault(m["url"].split("/")[2], threading.Lock()):
                with requests.get(m["url"], stream=True, timeout=120, headers={"User-Agent": "torque-stripe-studio/1.0 (documentary research)"}) as r:
                    if r.status_code in (429, 503) and i < 7: w = r.headers.get("retry-after") or ""; w = min(600, int(w) if w.isdigit() else 30 * (i + 1)) + 3; print("[real] wait", w, m["url"].split("/")[2], flush=True); time.sleep(w); continue
                    r.raise_for_status()
                    with open(t, "wb") as f: [f.write(b) for b in r.iter_content(1 << 20)]
                time.sleep(1.5 if "wikimedia" in m["url"] else 4 if "www.nasa.gov" in m["url"] else 0); break
        t.rename(p)
    return p


def from_footage(ep, work):
    """Footage scenes whose pictures were chosen by footage.choose become real scenes: photos move in 3D, films play full screen. Returns the sources."""
    M = {}; mv = ["in", "left", "arc", "right", "up", "out"]; k = 0
    for s in ep["scenes"]:
        if s["type"] != "footage" or not s.get("picked"): continue
        L, t = [], 0
        for j, g in enumerate(s["picked"]):
            c = g["clip"]; sh = (s.get("shots") or [{}])[min(g.get("shot", j), len(s.get("shots") or [{}]) - 1)]; fx, fy = (g.get("focus") or [.5, .45])[:2]; low = 0 < (c.get("height") or 0) < 620
            M[c["id"]] = dict(title=c["title"], maker=c["maker"], license=c["license"], license_url=c.get("license_url"), page=c["page"], url=c["url"], stream=not c.get("still"), still=bool(c.get("still")), height=c.get("height") or 0, credit=("" if g.get("exact") else "Archive, not the event. ") + f"{c['maker']}, {c['license']}"[:60])
            if c.get("still"): q = dict(p=c["id"], m=mv[k % 6], fx=fx, fy=fy, z=1.12 if sh.get("frame") == "close" else 1.0); k += 1
            else:
                cd = subprocess.run(["ffmpeg", "-hide_banner", "-ss", f"{max(0, g['t'] - .4):.2f}", "-i", c["url"], "-t", "2", "-vf", "cropdetect=24:4:0", "-f", "null", "-"], capture_output=True, text=True).stderr; import re; cr = re.findall(r"crop=(\d+:\d+:\d+:\d+)", cd)
                q = dict(f=c["id"], t=round(max(0, g["t"] - .4), 2), fx=fx, fy=fy, **({"crop": cr[-1]} if cr and all(int(z) > 100 for z in cr[-1].split(":")[:2]) else {}), **({"frame": "fit"} if low and j % 2 else {}))
            if j and sh.get("on"):
                try: w = when(s, sh)
                except SystemExit: w = 0
                if w > t + 1.2 and w < s["dur"] - 1: q["on"] = sh["on"]; t = w
            L.append(q)
        if any("on" in q for q in L[1:]) and not all("on" in q for q in L[1:]): [q.pop("on", None) for q in L]  # mixed cues: share the time evenly
        ov = list(s.get("ov", []))
        if s.get("label"): ov.append(dict(k="label", text=s["label"], sub=s.get("sub"), on=.4, off=min(5.5, s["dur"] - .2), **({"pos": "tl"} if s.get("big") else {})))
        if s.get("big"): ov.append(dict(k="big", text=s["big"]["text"], on=s["big"].get("on") or 1.0, size=170, color=s["big"].get("color", "amber")))
        s.update(type="real", clips=L, ov=ov); s.pop("picked", None)
    return M


def _one(a):
    c, m, src, d, n = a; d = Path(d); key = json.dumps([c, n, m["id"], VHS if m.get("vhs") else "", 3], sort_keys=True); k = d / "key.txt"
    if k.exists() and k.read_text() == key and len(list(d.glob("*.jpg"))) >= n: return d.name
    d.mkdir(parents=True, exist_ok=True); [f.unlink() for f in d.glob("*.jpg")]
    if "p" in c: photo.clip(src, d, n, c.get("m", "in"), c.get("fx", .5), c.get("fy", .5), c.get("z", 1.0), c.get("amp", 1.0), q=91)
    else:
        sp = c.get("sp", 1.0); fit = c.get("frame") == "fit"; vf = ",".join(x for x in (m.get("pre"), c.get("crop") and f"crop={c['crop']}", VHS if m.get("vhs") else None, f"setpts={1 / sp:.3f}*PTS" if sp != 1 else None, "minterpolate=fps=30:mi_mode=blend" if sp < 1 else "yadif=deint=interlaced,fps=30", "scale=-2:1080:flags=lanczos" if fit else "scale=1920:-2:flags=lanczos", "unsharp=5:5:0.45,noise=alls=5:allf=t") if x)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{c['t']:.2f}", "-i", str(src), "-t", f"{n / 30 + .2:.2f}", "-an", "-vf", vf, "-frames:v", str(n), "-q:v", "3", str(d / "%05d.jpg")], check=True)
        got = sorted(d.glob("*.jpg"))
        if not got: raise SystemExit(f"no picture at {c['t']}s of {m['id']}")
        import shutil
        for i in range(len(got), n): shutil.copy(got[-1], d / f"{i + 1:05d}.jpg")
    k.write_text(key); return d.name


def place(ep, ep_dir, work, workers=2, only=None, extra=None):
    """Fills in the timing and the frames of every clip. Returns the list of sources used, for the credits."""
    f = Path(ep_dir) / "media.json" if ep_dir else None; M = {**(json.loads(f.read_text()) if f and f.exists() else {}), **(extra or {})}; work = Path(work); jobs = []; led = []
    for s in ep["scenes"]:
        if s["type"] != "real": continue
        L = s["clips"]
        for i, c in enumerate(L): c["t0"] = 0.0 if i == 0 else round(when(s, c) - .06, 3) if "on" in c or "at" in c else None
        for i, c in enumerate(L):  # clips without a cue share the time between their neighbours
            if c["t0"] is None: j = next((q for q in range(i, len(L)) if L[q]["t0"] is not None), len(L)); end = L[j]["t0"] if j < len(L) else s["dur"]; c["t0"] = round(L[i - 1]["t0"] + (end - L[i - 1]["t0"]) / (j - i + 1), 3)
        for i, c in enumerate(L):
            nx = L[i + 1]["t0"] if i + 1 < len(L) else s["dur"]
            if nx - c["t0"] < .5: raise SystemExit(f"{s['id']}: clip {i + 1} is on screen for only {nx - c['t0']:.2f}s")
            sid = c.get("p") or c["f"]; m = dict(M[sid], id=sid); n = int((nx - c["t0"]) * 30) + 12; d = work / "clips" / f"{s['id']}_{i + 1}"; q = {k: v for k, v in c.items() if k not in ("on", "at", "n", "dt", "t0", "cr", "look")}
            jobs.append((q, m, m["url"] if m.get("stream") else str(fetch(m, work)), str(d), n)); c.update(dir=f"/work/clips/{d.name}/", fps=30, film="f" in c); c["frames"] = n; c.setdefault("cr", m.get("credit", "")); led.append(dict(scene=s["id"], id=sid, title=m["title"], maker=m["maker"], license=m["license"], page=m["page"], second=c.get("t"), exact=not c["cr"].startswith("Archive, not")))
    with ProcessPoolExecutor(workers) as ex: list(ex.map(_one, [j for j in jobs if not only or any(Path(j[3]).name.startswith(o) for o in only)]))
    for s in ep["scenes"]:
        for c in s.get("clips", []) if s["type"] == "real" else []: c["n"] = c.pop("frames")
    (work / "footage.json").write_text(json.dumps(led, indent=1)); return led


def natural(ep, ep_dir, work):
    """Real recorded sound from the films: [(start second, samples)]"""
    import numpy as np
    f = Path(ep_dir) / "media.json"; out = []
    if not f.exists(): return out
    M = json.loads(f.read_text())
    for s in ep["scenes"]:
        for h in s.get("nat", []):
            src = fetch(dict(M[h["f"]], id=h["f"]), work); af = h.get("af", "highpass=f=140,lowpass=f=4200,afftdn=nf=-28,acompressor=threshold=-24dB:ratio=4:attack=5:release=120:makeup=4"); raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(h["t"]), "-t", str(h["d"]), "-i", str(src), "-vn", "-af", af, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"], capture_output=True, check=True).stdout
            x = np.frombuffer(raw, np.float32).copy(); r = np.sqrt((x ** 2).mean()) + 1e-9; x *= 10 ** ((-20 + h.get("gain", 0)) / 20) / r; k = int(.06 * SR); x[:k] *= np.linspace(0, 1, k); x[-k:] *= np.linspace(1, 0, k); out.append((s["start"] + when(s, h), np.clip(x, -.95, .95)))
    return out
