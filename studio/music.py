"""Original score, composed by code for each film from the moods in the script. Nothing is sampled from any song,
so there is nothing for Content ID to match. Instruments: FluidR3 GM (MIT licence) through FluidSynth, plus synths made here."""
import subprocess, os, random, re
import numpy as np, soundfile as sf
from pathlib import Path
from scipy.signal import fftconvolve, butter, sosfilt
from .config import SR
SF2 = os.getenv("SOUNDFONT", "/usr/share/sounds/sf2/FluidR3_GM.sf2")
PIANO, CEL, VIB, MAR, ABASS, TREM, PIZZ, TIMP, STR, SLOW, CELLO, CBASS, BRASS, CLAR, CHOIR = 0, 8, 11, 12, 32, 44, 45, 47, 48, 49, 42, 43, 61, 71, 52
BPM = 84; B = 60 / BPM
PROG = [("Dm", [38, 50, 53, 57]), ("Bb", [34, 46, 50, 53]), ("Gm", [31, 43, 46, 50]), ("A", [33, 45, 49, 52])]
WARM = [[41, 53, 57, 60], [36, 52, 55, 60], [38, 50, 53, 57], [34, 46, 50, 53]]


class Score:
    def __init__(s): s.ev = []
    def n(s, prog, note, vel, t, d): s.ev.append((prog, int(note), int(max(1, min(127, vel))), float(t), float(max(.05, d))))

    def render(s, wav, dur, gain=.7):
        import mido
        progs = sorted({e[0] for e in s.ev}); chans = {}; free = [c for c in range(16) if c != 9]
        for p in progs: chans[p] = 9 if p == 128 else free.pop(0)
        mf = mido.MidiFile(ticks_per_beat=960); tr = mido.MidiTrack(); mf.tracks.append(tr); tr.append(mido.MetaMessage("set_tempo", tempo=1_000_000, time=0)); ms = []
        for p, c in chans.items():
            if p != 128: ms.append((0, 0, mido.Message("program_change", program=p, channel=c)))
            ms.append((0, 0, mido.Message("control_change", control=91, value=70, channel=c)))
        for p, n, v, t, d in s.ev:
            if t < dur: ms += [(t, 2, mido.Message("note_on", note=n, velocity=v, channel=chans[p])), (min(dur, t + d), 1, mido.Message("note_off", note=n, velocity=0, channel=chans[p]))]
        ms.sort(key=lambda q: (q[0], q[1])); last = 0
        for t, _, m in ms: k = round(t * 960); m.time = k - last; last = k; tr.append(m)
        mid = str(wav) + ".mid"; mf.save(mid)
        subprocess.run(["fluidsynth", "-ni", "-q", "-g", str(gain), "-r", str(SR), "-F", str(wav), SF2, mid], check=True, capture_output=True)
        x, _ = sf.read(wav, dtype="float32", always_2d=True); os.remove(mid); n = int(dur * SR); return np.pad(x, ((0, max(0, n - len(x))), (0, 0)))[:n]


def lp(x, f, o=2): return sosfilt(butter(o, f, fs=SR, output="sos"), x, axis=0).astype(np.float32)
def hp(x, f, o=2): return sosfilt(butter(o, f, "high", fs=SR, output="sos"), x, axis=0).astype(np.float32)


def pulse(S, t0, t1, lev=1.0, mar=False, bass=True, shaker=True):
    pat = [0, 2, 1, 3, 2, 1, 3, 2]; i = 0; t = t0
    while t < t1 - .08:
        name, ch = PROG[(i // 16) % 4]; k = pat[i % 8]; acc = 12 if i % 4 == 0 else 0
        S.n(PIZZ, ch[1 + k % 3] + 12, (44 + acc) * lev, t, B * .4)
        if mar and i % 2: S.n(MAR, ch[1 + (k + 1) % 3] + 24, 34 * lev, t, B * .4)
        if bass and i % 8 == 0: S.n(CBASS, ch[0], 66 * lev, t, B * 3.8)
        if i % 16 == 0: S.n(SLOW, ch[1], 42 * lev, t, B * 7.9); S.n(SLOW, ch[3], 38 * lev, t, B * 7.9)
        if shaker: S.n(128, 70, (26 + (10 if i % 2 else 0)) * lev, t, .1)
        if i % 16 == 14 and lev > .8: S.n(TIMP, 38, 52 * lev, t, 1)
        i += 1; t += B / 2


def when(s, h):
    if "at" in h: base = h["at"] if h["at"] >= 0 else s["dur"] + h["at"]
    else:
        m = [w for w in s["words"] if w["w"] == re.sub(r"[^a-z0-9']", "", h["on"].lower())]
        if not m: raise SystemExit(f"scene {s['id']}: cue word '{h['on']}' is not spoken")
        w = m[min(h.get("n", 0), len(m) - 1)]; base = w["e"] if h.get("end") else w["t"]
    return base + h.get("dt", 0)


def compose(ep, work):
    dur = ep["dur"]; S, D = Score(), Score(); n = int(dur * SR); sub = np.zeros(n, np.float32); tt = np.arange(n) / SR
    def drone(a, b, lev, f=36.71, fi=1.0, fo=.6):
        i, j = int(a * SR), min(n, int(b * SR)); 
        if j <= i: return
        q = tt[i:j]; e = np.minimum(1, (q - a) / fi) * np.minimum(1, np.maximum(0, (b - q)) / fo); sub[i:j] += lev * e * (np.sin(2 * np.pi * f * q) + .5 * np.sin(2 * np.pi * f * 2.003 * q) + .22 * np.sin(2 * np.pi * f * 3.01 * q + np.sin(q * .7))) * (1 + .12 * np.sin(2 * np.pi * .23 * q))
    def band(a, b):
        r = random.Random(3); bt = 60 / 126; ch = [[41, 57, 60, 65, 69], [38, 54, 60, 66, 69], [43, 58, 62, 65, 70], [36, 58, 64, 67, 70]]; i = 0; t = a; mel = 72
        while t < b:
            c = ch[(i // 4) % 4]; root = c[0]; walk = [root, root + 4 if root in (41, 36) else root + 3, root + 7, root + (9 if i % 8 < 4 else 10)][i % 4]
            D.n(ABASS, walk, 92 + r.randint(-6, 6), t, bt * .95); D.n(128, 51, 60 if i % 2 else 46, t, .2)
            if i % 2: D.n(128, 51, 38, t + bt * .66, .1); D.n(128, 44, 40, t, .1)
            if i % 4 in (1, 3) and r.random() > .25:
                for q in c[1:4]: D.n(VIB, q, 50 + r.randint(-6, 6), t + bt * .66, bt * .9)
            if r.random() > .38: mel = min((q + o for q in c[1:] for o in (0, 12)), key=lambda q: abs(q - (mel + r.choice([-4, -2, 2, 3, 5])))); D.n(CLAR, mel, 62 + r.randint(-8, 8), t + (bt * .66 if r.random() > .5 else 0), bt * r.choice([.6, .9, 1.6]))
            i += 1; t += bt
    band_end = None
    for s in ep["scenes"]:
        a, b, m = s["start"], s["start"] + s["dur"], s.get("mood", "investigate"); W = lambda w, k=0: a + when(s, {"on": w, "n": k})
        if m == "band": band(a - .0 if a > 0 else .15, b)
        elif m == "band_strain":
            stop = W(s.get("silence_on", s.get("drop", "stops"))) if s["words"] else b; band_end = stop; band(a, stop); drone(a, b - .9, .22, 36.7, 4, .02); [S.n(TREM, q, 30 + k * 7, a + k * (stop - a) / 6, (stop - a) / 6 + .1) for k in range(6) for q in (62, 63)]
        elif m == "void": drone(a + .2, b + .4, .3); S.n(PIANO, 26, 84, a + .6, 6); S.n(PIANO, 38, 60, a + .6, 6); S.n(CEL, 81, 34, a + 2.2, 3); S.n(CEL, 80, 30, a + 4.1, 3); [S.n(TREM, q, 34, b - 2.2, 2.2) for q in (50, 57, 62)]
        elif m == "title": 
            for q in (26, 38, 45, 50, 57): S.n(BRASS, q, 112, a + .62, 2.6); S.n(STR, q, 96, a + .62, 3.2)
            S.n(TIMP, 38, 118, a + .62, 2); S.n(TIMP, 33, 100, a + .8, 2); drone(a + .6, b + .3, .42, 36.7, .02, 1.5); S.n(PIANO, 26, 110, a + .62, 4)
        elif m in ("investigate", "investigate2", "math"): pulse(S, a + .2, b, {"investigate": .85, "investigate2": .95, "math": 1.0}[m], mar=m != "investigate"); drone(a, b, .10)
        elif m == "doubt": drone(a, b, .24); [S.n(TREM, q, 40, a, b - a) for q in (50, 56)]; [S.n(PIANO, q, 56, a + k * B * 2, B * 3) for k, q in enumerate([62, 65, 64, 61] * 6) if a + k * B * 2 < b - .3]
        elif m == "paper":
            hit = W(s["on"]) if isinstance(s.get("on"), str) and s["words"] else b; t = a + .3; k = 0
            while t < hit - .75: S.n(128, 76 if k % 2 else 77, 46, t, .1); t += B / 2; k += 1
            [S.n(TREM, q, v, a + (hit - a) * f, (hit - a) * .25 - (.5 if f == .75 else 0)) for f, v in ((0, 26), (.25, 34), (.5, 44), (.75, 56)) for q in (50, 57, 61 if f > .4 else 62)]; [S.n(p, q, v, hit, 3) for p, q, v in ((BRASS, 26, 100), (BRASS, 38, 92), (STR, 26, 90), (TIMP, 38, 118), (PIANO, 26, 112))]; drone(hit, b + .5, .4, 36.7, .02, 1.2)
        elif m == "worse":
            drone(a, b, .3); t = a + .4
            while t < b - .4: S.n(TIMP, 38, 58, t, .6); S.n(TIMP, 38, 42, t + B * .5, .6); t += B * 2
            t = a
            for k, q in enumerate([(38, 45, 50), (37, 45, 52), (36, 43, 51), (35, 43, 50), (34, 41, 50), (33, 45, 49)] * 3):
                if t < b: [S.n(SLOW, z, 52, t, min(B * 6, b - t)) for z in q]; t += B * 6
        elif m == "clock": drone(a, b, .14); [S.n(PIANO, q, 54, a + k * .75, 2.2) for k, q in enumerate([62, 57, 65, 64, 62, 57, 61, 64] * 5) if a + k * .75 < b - .3]; [S.n(SLOW, q, 36, a, b - a) for q in (38, 50)]
        elif m == "math2": drone(a, b, .2); [S.n(PIANO, q, 62, a + .2 + k * 1.1, 3) for k, q in enumerate([50, 57, 62, 65, 64, 61, 62]) if a + .2 + k * 1.1 < b]; [S.n(TREM, q, 32, a, b - a) for q in (57, 62)]
        elif m == "reveal": drone(a, b, .34); [S.n(TREM, q, 40 + 9 * k, a + k * (b - a) / 5, (b - a) / 5 + .05) for k in range(4) for q in (50 + k, 57 + k)]
        elif m == "reveal2": drone(a, b, .22); [S.n(CELLO, q, 74, a + .2 + t, d) for q, t, d in ((50, 0, 1.9), (53, 1.9, 1.0), (52, 2.9, 1.9), (45, 4.8, 2.6)) if a + t < b]; [S.n(SLOW, q, 40, a, b - a) for q in (38, 45)]
        elif m == "dread":  # one low note, a slow heart, a thread of high strings that keeps tightening
            drone(a, b, .3); t = a + .5; k = 0
            while t < b - .5: S.n(TIMP, 38, 46, t, .5); S.n(TIMP, 38, 32, t + .32, .5); t += 1.75; k += 1
            L = b - a; [S.n(TREM, q, v, a + L * f, L * .26) for f, q, v in ((0, 74, 20), (.25, 74, 26), (.25, 75, 18), (.5, 75, 32), (.5, 69, 26), (.75, 76, 38), (.75, 75, 30))]; [S.n(PIANO, q, 44, a + 1.1 + i * 3.4, 4) for i, q in enumerate([50, 49, 48, 45] * 3) if a + 1.1 + i * 3.4 < b - .8]; [S.n(SLOW, q, 34, a, L) for q in (38, 45)]
        elif m == "elegy":  # for the names: slow strings, one cello, a few piano notes
            t = a + .2; k = 0; C4 = [(38, 50, 53, 57), (34, 46, 53, 58), (41, 48, 53, 57), (36, 48, 52, 55)]; mel = [(69, 2.2), (65, 1.1), (67, 1.1), (62, 2.6), (65, 1.2), (64, 1.2), (60, 2.4), (64, 2.0), (62, 3.0)]
            while t < b - .3: c = C4[k % 4]; d = min(4.8, b - t + .6); [S.n(SLOW, q, 46, t, d) for q in c]; S.n(PIANO, c[3] + 12, 44, t + .1, 4); S.n(PIANO, c[2] + 12, 38, t + 2.5, 3); t += 4.8; k += 1
            t = a + 1.4
            for q, d in mel * 2:
                if t > b - .8: break
                S.n(CELLO, q - 12, 66, t, min(d, b - t + .4)); t += d
        elif m == "hope":  # the warmth comes back
            t = a + .1; k = 0; C5 = [(41, 53, 57, 60), (40, 52, 55, 60), (38, 53, 57, 62), (34, 50, 53, 58), (45, 53, 57, 60), (43, 50, 55, 58), (36, 52, 55, 60)]
            while t < b - .2:
                c = C5[k % 7]; d = min(3.6, b - t + .5); v = min(64, 42 + k * 4); [S.n(SLOW, q, v, t, d) for q in c]; [S.n(PIANO, q + 12, 46 + (z == 0) * 8, t + z * .45, 1.8) for z, q in enumerate((c[1], c[2], c[3], c[2], c[1] + 12, c[3], c[2], c[3])) if t + z * .45 < b - .1]; S.n(CELLO, c[3], 50, t + .9, max(.4, d - 1)); t += 3.6; k += 1
        elif m == "silence": pass
        elif m in ("after", "warm"):
            t = a + .3; k = 0
            while t < b - .2:
                c = WARM[k % 4]; [S.n(SLOW, q, 40, t, B * 4.1) for q in c[:3]]; [S.n(PIANO, c[1 + z % 3] + 12, 50 - 4 * (z % 2), t + z * B, 2.4) for z in range(4) if t + z * B < b]; t += B * 4; k += 1
        elif m == "last": drone(a, b + .5, .2); e = s["words"][-1]["t"] + a if s["words"] else a + 1; [S.n(p, q, v, e, 5) for p, q, v in ((PIANO, 26, 96), (PIANO, 38, 70), (PIANO, 57, 58), (PIANO, 64, 52), (SLOW, 38, 58), (SLOW, 57, 48))]
        elif m == "end": pulse(S, a + .1, b - 1.6, 1.05, mar=True); [S.n(SLOW, q, 62, b - 1.6, 3) for q in (38, 50, 57, 62)]; S.n(TIMP, 38, 96, b - 1.6, 2)
    work = Path(work); x = S.render(work / "score.wav", dur, .8) if S.ev else np.zeros((n, 2), np.float32)
    r = np.random.default_rng(4); L = int(2.6 * SR); ir = r.standard_normal((L, 2)).astype(np.float32) * np.exp(-np.arange(L) / SR * 2.6)[:, None]; ir = lp(hp(ir, 180), 5200); ir /= np.sqrt((ir ** 2).sum(0)); wet = np.stack([fftconvolve(x[:, c], ir[:, c])[:n] for c in (0, 1)], 1); x = x * .85 + wet * .5; x += (lp(sub, 170)[:, None]) * .5
    if D.ev:  # the band in the room: heard across a lobby, not on a record
        d = D.render(work / "band.wav", dur, .8); d = lp(hp(d, 140), 2300) ; dw = np.stack([fftconvolve(d[:, c], ir[:, c])[:n] for c in (0, 1)], 1); d = d * .8 + dw * .6
        mur = lp(hp(r.standard_normal((n, 2)).astype(np.float32), 240), 1100); am = lp(np.abs(r.standard_normal((n, 1)).astype(np.float32)), 3.0); mur *= .5 + 3 * am; e = max(q[3] for q in D.ev) if band_end is None else band_end; env = np.minimum(1, tt / .8) * np.clip((e - tt) / .06, 0, 1); x += (d * 1.0 + mur * .05) * env[:, None]
    return x.astype(np.float32)
