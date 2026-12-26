"""Turns a script (episode.json) into an exact timeline: voice first, then every picture and sound hangs off spoken words."""
import json, hashlib
import numpy as np, soundfile as sf
from pathlib import Path
from . import voice
from .config import CFG, SR, CACHE


def build(ep_path, work):
    ep_path = Path(ep_path); ep = json.loads(ep_path.read_text()); work = Path(work); work.mkdir(parents=True, exist_ok=True)
    T = 0.0; chunks = []; srt = []; aligned = total = 0; pf = ep_path.parent / "voice" / "pauses.json"; PA = json.loads(pf.read_text()) if pf.exists() else {}
    for s in ep["scenes"]:
        s["start"] = round(T, 4); s["words"] = []; t = s.get("pre", .22)
        for n, l in enumerate(s.get("say", [])):
            l = {"text": l} if isinstance(l, str) else dict(l); g = PA.get(f"{s['id']}_{n + 1}"); l.setdefault("pause", max(.12, round(g * .85, 2)) if g else .3); s["say"][n] = l; own = ep_path.parent / "voice" / f"{s['id']}_{n + 1}.wav"
            if own.exists():
                a, sr = sf.read(own, dtype="float32", always_2d=True); x = voice.polish(voice._trim(a.mean(1), sr), sr)
            else:
                h = hashlib.md5(json.dumps([l.get("tts") or l["text"], l.get("speed", 1), CFG["voice"], voice.CHAIN]).encode()).hexdigest()[:16]; f = CACHE / f"v_{h}.wav"
                if f.exists(): x = sf.read(f, dtype="float32")[0]
                else: x = voice.synth(l.get("tts") or l["text"], l.get("speed", 1)); sf.write(f, x, SR, subtype="FLOAT")
            w, ok = voice.align(x, l.get("tts") or l["text"]); aligned += ok; total += 1
            s["words"] += [{"w": q[0], "t": round(t + q[1], 3), "e": round(t + q[2], 3)} for q in w]
            chunks.append((T + t, x)); srt.append((T + t, T + t + len(x) / SR, l["text"])); t += len(x) / SR + l.get("pause", .3)
        d = s.get("dur") or (t - (s["say"][-1].get("pause", .3) if s.get("say") and isinstance(s["say"][-1], dict) else .3 if s.get("say") else 0) + s.get("post", .4))
        s["dur"] = round(max(d, s.get("min", 0)), 4); T += s["dur"]
    ep["dur"] = round(T, 3); vo = np.zeros(int(T * SR) + SR, np.float32)
    for at, x in chunks: i = int(at * SR); vo[i:i + len(x)] += x[:len(vo) - i]
    sf.write(work / "vo.wav", vo, SR, subtype="FLOAT")
    ep["shakes"] = [{"at": when(s, h) + s["start"], "amp": h["shake"]} for s in ep["scenes"] for h in s.get("sfx", []) if h.get("shake")]
    fm = lambda q: f"{int(q // 3600):02}:{int(q % 3600 // 60):02}:{int(q % 60):02},{int(q % 1 * 1000):03}"; out = []; k = 1
    for a, b, tx in srt:  # captions: split long lines so each stays on screen comfortably
        ws = tx.split(); n = max(1, round(len(ws) / 9)); step = len(ws) / n
        for i in range(n): p = ws[round(i * step):round((i + 1) * step)]; out.append(f"{k}\n{fm(a + (b - a) * i / n)} --> {fm(a + (b - a) * (i + 1) / n)}\n{' '.join(p)}\n"); k += 1
    (work / "captions.srt").write_text("\n".join(out)); (work / "timeline.json").write_text(json.dumps(ep, indent=1))
    print(f"[timeline] {ep['dur']:.1f}s, {len(ep['scenes'])} scenes, {aligned}/{total} lines word-aligned")
    return ep


def when(s, h):
    if "at" in h: base = h["at"] if h["at"] >= 0 else s["dur"] + h["at"]
    else:
        m = [w for w in s["words"] if w["w"] == voice.norm(h["on"])]
        if not m: raise SystemExit(f"scene {s['id']}: cue word '{h['on']}' is not spoken")
        w = m[min(h.get("n", 0), len(m) - 1)]; base = w["e"] if h.get("end") else w["t"]
    return base + h.get("dt", 0)
