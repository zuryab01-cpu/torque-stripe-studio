"""The sound. Every cut, text and picture gets its own sound from a pool of hundreds, and the same one never comes back within two minutes.
Layers: voice, real recorded sound, places (car, wind, room), effects, music that breathes with the voice and stops dead before the big lines."""
import json, re, subprocess, random
from pathlib import Path
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt
from .config import ROOT, SR, CACHE
KIT = ROOT / "assets" / "sfx"
ROLE = {  # which sounds may play for which job
    "whip": r"^(p-whoosh|whoosh-(fast|medium)|swish|swipe-(fast|medium)|zip-|move-(zoom|spin|spring)|r-move-[123]$|r-speed)", "rgb": r"^(digital-(glitch|breach|corrupt|scramble|interference|signal|static|hacker|blip)|r-move-warp|p-glitch)", "punch": r"^(impact-(light|medium)|click-(clap|snap|latch|rocker)|mechanical-(latch|lock|switch)|foley-(wood|card)|r-click|p-hit)", "burn": r"^(p-film burn|p-fire|reverse-whoosh-(medium|long)-soft|whoosh-slow)", "ink": r"^(shimmer-(medium|long)-soft|reverse-whoosh-(short|medium)-soft|foley-fabric|appear-(dissolve|materialise)|p-reverse)", "dip": r"^(bass-(rumble|sub)|faller-[12]s-soft|boom-(hit|drop)-soft|impact-deep-soft|p-sub)",
    "slats": r"^(r-wipe|mechanical-(slider|ratchet)|p-metal|foley-(plastic|glass)-slide)", "through": r"^(p-whoosh|transform-(stretch|grow|morph)|riser-1s|zip-out|move-zoom|r-riser$|p-riser)", "flash": r"^(mechanical-shutter|p-camera)", "tvoff": r"^(digital-power-down|click-toggle-off|p-tv|digital-static)", "roll": r"^(p-projector|p-tape|mechanical-ratchet|digital-radio)", "slide": r"^(props-page|foley-(paper|card)-slide|swipe-slow|p-paper)", "spin": r"^(move-spin|whoosh-medium|r-speed)", "fade": r"^(shimmer-long-soft|tone-ding-low|sting-airy|p-reverse)",
    "hit": r"^(impact-(deep|heavy)|boom-hit|cinematic-(drum-big|metal-big|slam-big)|bass-808|r-impact|p-hit|p-boom|p-door slam|p-drum)", "bighit": r"^(p-drum|p-horror|boom-(hit|drop)-strong|cinematic-(drum-massive|metal-massive|slam-massive|thunder)|p-boom|p-hit)", "quote": r"^(p-horror|sting-(minimal|airy)|impact-deep-soft|bass-sub-drop-short|p-sub|p-reverse)", "number": r"^(data-(countup-short|number-land|tick)|r-count|digital-(process|scan)|tone-step)", "type": r"^(keyboard-(typing|letter)|p-typewriter key|r-type)", "doc": r"^(props-page|foley-paper|props-book|p-paper)", "mark": r"^(writing-(highlighter|marker))", "cards": r"^(whoosh-slow|shimmer-(short|medium)|p-camera|foley-card)", "map": r"^(digital-(scan|blip|process)|tone-|data-(tick|chart)|r-button)", "rise": r"^(riser-[24]s|reverse-whoosh-long|r-riser|p-riser)"}
DB = dict(whip=-22, rgb=-23, punch=-22, burn=-21, ink=-25, dip=-18, slats=-21, through=-21, flash=-20, tvoff=-21, roll=-23, slide=-22, spin=-21, fade=-27, hit=-15, bighit=-11.5, quote=-19, number=-23, type=-27, doc=-22, mark=-24, cards=-22, map=-24, rise=-21, foley=-19, bed=-31)


def lufs(p):
    e = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(p), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", e)[-1]), float(re.findall(r"Peak:\s+(-?[\d.inf]+) dBFS", e)[-1])


def read(p, sec=None):
    raw = subprocess.run(["ffmpeg", "-v", "error"] + (["-t", str(sec)] if sec else []) + ["-i", str(p), "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"], capture_output=True).stdout; return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()


def longer(x, n, sec=4.0):
    """A piece of music that is long enough: its faded end is left out and it starts again softly, with both ends laid over each other."""
    if len(x) >= n: return x[:n].copy()
    k = len(x) // SR; r = np.array([np.sqrt((x[i * SR:(i + 1) * SR] ** 2).mean()) + 1e-9 for i in range(k)]); f = int(sec * SR)
    if k > 20: good = np.where(r > np.median(r) * .45)[0]; x = x[max(0, good[0] - 1) * SR:(good[-1] + 1) * SR]
    w = np.linspace(0, 1, f)[:, None]; y = x.copy()
    while len(y) < n: y = np.concatenate([y[:-f], y[-f:] * np.sqrt(1 - w) + x[:f] * np.sqrt(w), x[f:]])
    return y[:n].copy()


def level(x, db):
    m = np.abs(x).max(1); n = 2400; k = len(m) // n
    e = np.sqrt((x[:k * n].reshape(k, n, 2) ** 2).mean((1, 2))).max() if k else np.sqrt((x ** 2).mean()) + 1e-6; return x * (10 ** (db / 20) / (e + 1e-7))


def trim(x, thr=.01):
    m = np.abs(x).max(1); i = np.where(m > thr * m.max())[0]; return x[max(0, i[0] - 200):i[-1] + 2000] if len(i) else x


def speed(x, r): i = np.arange(0, len(x) - 1, r); return np.stack([np.interp(i, np.arange(len(x)), x[:, c]) for c in (0, 1)], 1).astype(np.float32)


def tail(x, sec=1.6, wet=.22, seed=1):
    r = np.random.RandomState(seed); n = int(sec * SR); h = r.randn(n, 2) * np.exp(-np.linspace(0, 6.5, n))[:, None]; h = np.stack([np.convolve(h[:, c], np.ones(9) / 9, "same") for c in (0, 1)], 1); h /= np.sqrt((h ** 2).sum(0)); L = len(x) + n; F = 2 ** int(np.ceil(np.log2(L))); y = np.fft.irfft(np.fft.rfft(x, F, 0) * np.fft.rfft(h, F, 0), F, 0)[:L]; o = np.zeros((L, 2), np.float32); o[:len(x)] = x; return (o + y * wet).astype(np.float32)


class Library:
    def __init__(s, pool=None, seed=7):
        """pool: {id: {"file": path, "sync": seconds}} sounds that were found online or belong to the person's own pack"""
        s.S = {q["id"]: dict(file=KIT / q["file"], sync=q["sync"]["at"]) for q in json.loads((KIT / "sounds.json").read_text())["sounds"]}; s.S.update(pool or {}); s.last = {}; s.r = random.Random(seed); s.log = []
    def pick(s, role, t, gap=120):
        C = [i for i in s.S if re.search(ROLE[role], i)]; s.r.shuffle(C); C.sort(key=lambda i: s.last.get(i, -999)); i = C[0]; s.last[i] = t; fam = [j for j in C if j.rsplit("-", 1)[0] == i.rsplit("-", 1)[0]]
        for j in fam: s.last[j] = max(s.last.get(j, -999), t - gap / 2)  # brothers of this sound rest too
        return i
    def get(s, i, rate=1.0):
        q = s.S[i]; x = trim(read(q["file"], 11)); return (speed(x, rate) if abs(rate - 1) > .01 else x), q.get("sync", 0) / rate


def window(x, sy, role):
    """A long sound may arrive early and ring out, but it never stays over the voice."""
    pre, post = dict(bighit=(1.8, 5.5), hit=(.5, 2.8), rise=(5, .4), quote=(1.0, 3.2), dip=(.8, 3.2), burn=(.8, 2), fade=(1.2, 2.2), ink=(1, 1.6), type=(.1, 1.4), cards=(.5, 2)).get(role, (.55, 1.5)); a = max(0, int((sy - pre) * SR)); b = min(len(x), int((sy + post) * SR)); x = x[a:b].copy(); i, o = min(len(x) // 3, int(.12 * SR)) if a else 1, min(len(x) // 3, int((.9 if post > 2 else .35) * SR)) if b < len(x) + a else 1; x[:i] *= np.linspace(0, 1, i)[:, None]; x[-o:] *= np.linspace(1, 0, o)[:, None]; return x, sy - a / SR


def cues(plan):
    """What should be heard, and when: [(second, role, gain)]"""
    C = []
    for a, b in zip(plan["shots"], plan["shots"][1:]):
        k = b.get("tr"); t = b["start"]
        if k: C.append((t, "whip" if k.startswith("whip") else k, 0))
        if b["k"] == "d": C.append((t + .05, "doc", 0)); C.append((t + max(.9, min((b["end"] - t) * .5, 2.4)), "mark", 0))
        if b["k"] == "cards": C.append((t, "cards", 0))
        if b["k"] == "map": C.append((t + .3, "map", 0))
        if b["k"] == "title": C += [(t + .75, "bighit", 1), (t - 1.2, "rise", 0)]
    for x in plan["texts"]:
        blk = any(q["k"] == "black" and q["start"] - .1 <= x["start"] < q["end"] for q in plan["shots"]); tx = x["a"][0]
        if x["k"] == "t": C.append((x["start"] + .05, "type", 0))
        elif blk: C.append((x["start"], "bighit", 0))
        elif tx[0] == '"': C.append((x["start"], "quote", 0))
        elif tx[0].isdigit(): C.append((x["start"], "number", 0)); C.append((x["start"] + .25, "hit", -3))
        else: C.append((x["start"], "hit", -1))
    return sorted(C)


def mix(plan, work, lib, foley, music, real=None):
    """foley: {name: file}, music: {name: {"file", "at", "gain"}}, real: [(second, samples)]"""
    work = Path(work); N = int(plan["dur"] * SR) + SR // 2; vo = sf.read(work / "vo.wav", dtype="float32")[0]; vo = np.pad(vo, (0, max(0, N - len(vo))))[:N]; r = random.Random(3); fx = np.zeros((N, 2), np.float32); bed = np.zeros((N, 2), np.float32); log = []
    def add(buf, t, x):
        p = int(t * SR)
        if p < 0: x = x[-p:]; p = 0
        m = min(len(x), N - p)
        if m > 0: buf[p:p + m] += x[:m]
    for t, role, g in cues(plan):
        i = lib.pick(role, t); x, sy = lib.get(i, r.uniform(.9, 1.12) if role not in ("type", "number", "mark") else r.uniform(.96, 1.05)); x, sy = window(x, sy, role); x = level(x, DB[role] + g)
        if role == "type": x = x[:int(1.3 * SR)].copy(); x[-4000:] *= np.linspace(1, 0, min(4000, len(x)))[-len(x[-4000:]):, None]
        if role in ("hit", "bighit", "quote", "dip"): x = tail(x, 2.4 if role == "bighit" else 1.5, .3 if role == "bighit" else .2, len(log))
        pan = r.uniform(-.25, .25) if role in ("whip", "punch", "map", "slide", "rgb") else 0; x = x * np.array([1 - max(0, pan), 1 + min(0, pan)], np.float32); add(fx, t - sy, x); log.append((round(t, 2), role, i))
    P = plan["shots"]
    for e in plan["sounds"]:
        f = foley.get(e["a"][0])
        if not f: continue
        f, lp = f; x = trim(read(f, 30), .02); x = sosfilt(butter(3, lp, fs=SR, output="sos"), x, axis=0).astype(np.float32) if lp else x; t = e["start"]; j = max(i for i, q in enumerate(P) if q["start"] <= t + .12); end = P[j]["end"]
        while j + 1 < len(P) and (P[j + 1].get("sub") or 0) and P[j + 1]["start"] - end < .1: j += 1; end = P[j]["end"]
        L = end - t
        if len(x) / SR > 3.2 or re.search(r"wind|driving|clock|ocean|rain|room|hum|heartbeat|crowd|classroom|train|birds|static", e["a"][0]):  # a place: runs under the shot and fades away
            n = int((L + 1.6) * SR)
            if len(x) < n: q = int(.25 * SR); y = x.copy(); 
            while len(x) < n and len(x) > SR // 2: w = np.linspace(0, 1, q)[:, None]; x = np.concatenate([x[:-q], x[-q:] * (1 - w) + y[:q] * w, y[q:]])
            x = x[:n].copy(); a, b = int(.35 * SR), int(1.5 * SR); a = min(a, len(x) // 3); b = min(b, len(x) // 2); x[:a] *= np.linspace(0, 1, a)[:, None]; x[-b:] *= np.linspace(1, 0, b)[:, None]; add(bed, t - .15, level(x, DB["bed"] + 5)); log.append((round(t, 2), "place", e["a"][0]))
        else: x = level(x, DB["foley"]); b = min(len(x) // 3, 6000); x[-b:] *= np.linspace(1, 0, b)[:, None]; add(fx, t, x); log.append((round(t, 2), "foley", e["a"][0]))
    # music: one real piece for each part of the story, cut on the turn, silent before the heaviest lines
    mu = np.zeros((N, 2), np.float32); seg = []
    for s in plan["scenes"]:
        m = s.get("music")
        if seg and seg[-1][0] == m or (seg and not m): seg[-1][2] = s["end"]
        else: seg.append([m, s["start"], s["end"]])
    for m, a, b in seg:
        if not m or m not in music: continue
        q = music[m]; x = read(q["file"])[int(q.get("at", 0) * SR):]; n = int((b - a + 1.8) * SR)
        x = longer(x, n); e = np.sqrt((x ** 2).mean()) + 1e-6; x *= 10 ** ((-21 + q.get("gain", 0)) / 20) / e; i, o = int(q.get("in", .9) * SR), int(1.8 * SR); x[:i] *= np.linspace(0, 1, i)[:, None] ** .7; x[-o:] *= np.linspace(1, 0, o)[:, None]; add(mu, a - .5, x)
    hop = 480; e = np.sqrt(np.add.reduceat(vo ** 2, np.arange(0, N, hop)) / hop); on = (e > .012).astype(float); g = np.zeros(len(on)); v = 0
    for i, q in enumerate(on): v += (q - v) * (.3 if q > v else .018); g[i] = v
    duck = 10 ** (-(9.5 * g) / 20); hush = np.ones(len(on)); T = np.arange(len(on)) * hop / SR
    for q in P:
        if q["k"] == "black": hush *= 1 - np.clip(np.minimum((T - q["start"] + .35) / .3, (q["end"] + .5 - T) / .8), 0, 1)
    for a, b in plan.get("hush", []): hush *= 1 - np.clip(np.minimum((T - a + .3) / .3, (b + .6 - T) / .9), 0, 1)
    rl = np.zeros(N, np.float32); H = np.arange(len(on)) * hop; bq = 10 ** (-(4 * g) / 20); lead = SR; sv = sm = 0.0; sn = 0; raw = work / "raw.wav"; step = 30 * SR
    for t, x in real or []: p = int(t * SR); m = min(len(x), N - p); rl[p:p + m] += x[:m]
    with sf.SoundFile(raw, "w", SR, 2, subtype="FLOAT") as out_f:  # half a minute at a time, so an hour-long film fits in memory
        for p in range(0, N, step):
            q = min(N, p + step); k = np.arange(p, q); env = np.interp(k, H, duck * hush).astype(np.float32)[:, None]; bd = np.interp(k, H, bq).astype(np.float32)[:, None]; b = max(0, p - lead); v2 = tail(np.repeat(vo[b:q, None], 2, 1), .5, .05, 5)[p - b:q - b]; mq = mu[p:q] * env
            out_f.write(mq + bed[p:q] * bd + fx[p:q] * .95 + v2 + rl[p:q, None] * .9); z = np.repeat(on[p // hop:q // hop + 1] > .5, hop)[:q - p]; sv += float((vo[p:q][:len(z)][z].astype(np.float64) ** 2).sum()); sm += float((mq[:len(z)][z].astype(np.float64) ** 2).sum()) / 2; sn += int(z.sum())
    i0, _ = lufs(raw); gain = -14 - i0; out = work / "mix.wav"
    for _ in range(3):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-af", f"volume={gain:.2f}dB,aresample=192000,alimiter=limit=0.72:attack=2:release=70:level=false", "-ar", str(SR), "-c:a", "pcm_s24le", str(out)], check=True); i1, pk = lufs(out)
        if abs(i1 + 14) < .3: break
        gain += -14 - i1
    (work / "sounds.json").write_text(json.dumps(log, indent=0)); vr = np.sqrt(sv / max(1, sn)); mr = np.sqrt(sm / max(1, sn)) + 1e-9; from collections import Counter; c = Counter(q[2] for q in log); R = dict(lufs=i1, peak=pk, voice_over_music_db=round(20 * np.log10(vr / mr), 1), sounds=len(log), different=len(c), most_used=c.most_common(3), per_minute=round(len(log) / plan["dur"] * 60, 1)); print("[sound]", R); return R


def assign(plan, seed=5):
    """Chooses how each picture arrives. Quiet parts only get quiet moves. The same move never comes twice in a row."""
    r = random.Random(seed); P = plan["shots"]; hist = []; soft = {"grief", "hope", "last"}; feel = {s["id"]: s.get("feel") for s in plan["scenes"]}; big = ["burn", "slats", "tvoff", "dip", "ink", "burn", "slats"]; mid = ["rgb", "whipl", "through", "flash", "roll", "whipr", "slide", "spin", "whipu", "rgb", "through", "whipd"]; nb = nm = 0; since = 0
    for i, (a, b) in enumerate(zip(P, P[1:])):
        d = min(a["end"] - a["start"], b["end"] - b["start"]); q = None; new = a["scene"] != b["scene"]; f = feel.get(b["scene"])
        if b["k"] == "title" or b["k"] == "end": q = "dip"
        elif b["k"] == "black": q = "tvoff" if d > 1.2 and "tvoff" not in hist[-6:] else None
        elif a["k"] == "black": q = r.choice(["punch", "flash"])
        elif new: q = "dip" if f in soft else big[nb % len(big)]; nb += 1
        elif f in soft: q = r.choice(["fade", "fade", "ink", None]) if d > 1.8 else None
        elif b["k"] == "d": q = r.choice(["slide", "ink", "through"])
        elif b["k"] == "cards": q = "through"
        elif b["k"] == "map": q = ["slats", "whipl", "whipr"][nm % 3]; nm += 1
        elif b["k"] == "old": q = "roll"
        elif b.get("sub"): q = r.choice(["punch", None, "punch"])
        elif f == "dread" and b["k"] in ("p", "f"): q = r.choice([None, "fade", None, "ink"])
        else:
            since += 1
            if since >= r.choice([2, 2, 3]): q = mid[nm % len(mid)]; nm += 1; since = 0
            elif r.random() < .35: q = "punch"
        from .look import LEN
        if q and (d < LEN[q] * 1.15 or (hist and hist[-1] == q and q != "fade")): q = "punch" if d > .5 and (not hist or hist[-1] != "punch") else None
        if b.get("dur") and b["k"] == "f": q = None
        b["tr"] = q; hist.append(q)
    return plan
