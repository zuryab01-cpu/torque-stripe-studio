"""Voice on top, music ducks under it, effects cut through, final loudness matches YouTube (-14 LUFS)."""
import re, subprocess, json
import numpy as np, soundfile as sf
from pathlib import Path
from . import music, sfx
from .config import CFG, SR


def lufs(p):
    e = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(p), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", e)[-1]), float(re.findall(r"Peak:\s+(-?[\d.inf]+) dBFS", e)[-1])


def mix(ep, work, ep_dir=None):
    work = Path(work); vo = sf.read(work / "vo.wav", dtype="float32")[0]; n = int(ep["dur"] * SR); vo = np.pad(vo, (0, max(0, n - len(vo))))[:n].copy()
    if ep_dir:  # real recorded sound is ducked for like a voice
        from .real import natural
        for at, x in natural(ep, ep_dir, work): p = int(at * SR); m = min(len(x), n - p); vo[p:p + m] += x[:m]
    mu = music.compose(ep, work); a = np.abs(mu).max(1); act = a > .003; mu *= 10 ** (-21 / 20) / (np.sqrt((mu[act] ** 2).mean()) + 1e-9)
    hop = 480; e = np.sqrt(np.add.reduceat(vo ** 2, np.arange(0, n, hop)) / hop); on = (e > .012).astype(float); g = np.zeros(len(on)); v = 0  # duck fast, come back slowly
    for i, q in enumerate(on): v += (q - v) * (.35 if q > v else .022); g[i] = v
    duck = 10 ** (-(CFG.get("duck_db", 9.5) * np.interp(np.arange(n), np.arange(len(g)) * hop, g)) / 20); fx, log = sfx.place(ep, n)
    m = mu * duck[:, None]; m = np.tanh(m * 1.1) / 1.1; st = m + vo[:, None] * 1.0 + fx * .9; raw = work / "mix_raw.wav"; sf.write(raw, st, SR, subtype="FLOAT"); i0, _ = lufs(raw); out = work / "mix.wav"; gain = CFG["loudness"] - i0
    for _ in range(3):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-af", f"volume={gain:.2f}dB,alimiter=limit=0.74:attack=2:release=60:level=false", "-ar", str(SR), "-c:a", "pcm_s24le", str(out)], check=True); i1, pk = lufs(out)
        if abs(i1 - CFG["loudness"]) < .3: break
        gain += CFG["loudness"] - i1
    sf.write(work / "music_only.wav", m, SR); (work / "sfx_log.json").write_text(json.dumps(log)); vr = np.sqrt((vo[np.abs(vo) > .01] ** 2).mean()); mr = np.sqrt((m[np.interp(np.arange(n), np.arange(len(on)) * hop, on) > .5] ** 2).mean())
    r = {"lufs": i1, "peak": pk, "voice_over_music_db": round(20 * np.log10(vr / mr), 1), "sfx": len(log)}; print("[mix]", r); return r
