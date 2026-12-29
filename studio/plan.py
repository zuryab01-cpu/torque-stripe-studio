"""Turns film.txt and the recorded voice into an exact timeline: every word, picture, text and sound with its second."""
import json, re
from pathlib import Path
import numpy as np, soundfile as sf
from . import story, voice
from .config import SR
PIC = story.SHOT | {"d"}


def words(t): return [w for w in (voice.norm(q) for q in re.split(r"[\s\u2014-]+", t)) if w]


OPT = r"(dur|sound|sp|ring|burst) "


def entry(m, k, scene):
    """One mark of film.txt as a picture, text or sound."""
    a = m.get("a", []); o = {q.split(" ", 1)[0]: q.split(" ", 1)[1] for q in a[1:] if re.match(OPT, q)} if k in ("f", "p") else {}
    return dict(k=k, a=[q for q in a if not re.match(OPT, q)] if k in ("f", "p") else a, scene=scene, **o), o


def build(ep_dir, work):
    """voice/takes.json says which scenes each recording holds: [{"file": "take1.wav", "scenes": ["open", "bob"]}]"""
    D = Path(ep_dir); work = Path(work); work.mkdir(parents=True, exist_ok=True); meta, S = story.read(D / "film.txt"); by = {s["id"]: s for s in S}; A = {}; story.shots(S)
    for tk in json.loads((D / "voice" / "takes.json").read_text()):
        x, sr = sf.read(D / "voice" / tk["file"], dtype="float32", always_2d=True); y = voice.polish(voice.mend(x.mean(1), sr, D, tk["file"]), sr); L = [(k, i) for k in tk["scenes"] for i, l in enumerate(by[k]["lines"]) if l["text"]]; w, ok = voice.align(y, " ".join(by[k]["lines"][i]["text"] for k, i in L)); print(f"[plan] {tk['file']}: {len(y) / SR:.0f}s, {len(w)} words, aligned {ok}"); p = 0
        for k, i in L: n = len(words(by[k]["lines"][i]["text"])); A[k, i] = (y, w, p, n); p += n
        if p != len(w): raise SystemExit(f"{tk['file']}: {len(w)} words heard, {p} written")
    T = .5; vo = []; W = []; P = []; X = []; Z = []; sc = []; srt = []; mc = -1
    for s in S:
        t0 = T
        if s["id"] == "title": P.append(dict(k="title", start=T, a=[s["text"], s.get("sub", "")], key="title", scene="title")); T += float(s["dur"])
        elif s["id"] == "end": P.append(dict(k="end", start=T, a=[s.get("next", "")], key="end", scene="end")); T += float(s["dur"])
        for i, l in enumerate(s["lines"]):
            tx = l["text"]; raw = tx.split(); cnt = [len(words(q)) for q in raw]; cum = [0]
            for c in cnt: cum.append(cum[-1] + c)
            show = []
            for q, c in zip(raw, cnt): show += [q] + [""] * (c - 1) if c else []
            y, w, p0, n = A.get((s["id"], i), (None, [], 0, 0)); g = w[p0:p0 + n]
            def cutat(j):  # a quiet place just before word j of this line
                a = g[j - 1][2] if j > 0 else (w[p0 - 1][2] if p0 else max(0, g[0][1] - .4)); b = g[j][1] if j < n else (w[p0 + n][1] if p0 + n < len(w) else g[-1][2] + .5); m = (a + b) / 2
                if b - a > .5: m = (a + .22) if j >= n else (b - .18 if j == 0 else m)
                return m, b - a
            pos = 0; lt = T
            def speak(j):
                nonlocal pos, T
                if j <= pos or not n: return
                a, b = cutat(pos)[0], cutat(j)[0]; seg = y[int(a * SR):int(b * SR)].copy(); k = min(len(seg) // 2, int(.012 * SR)); seg[:k] *= np.linspace(0, 1, k); seg[-k:] *= np.linspace(1, 0, k); vo.append((T, seg)); [W.append(dict(w=q[0], d=show[z], t=round(T + q[1] - a, 3), e=round(T + q[2] - a, 3), scene=s["id"])) for z, q in zip(range(pos, j), g[pos:j])]; T += b - a; pos = j
            onset = lambda: T + (g[pos][1] - cutat(pos)[0] - .07 if n and pos < n else 0)
            for m in l["marks"]:
                mc += 1
                if m["k"] == "e": continue  # for the narrator, not for the screen
                speak(cum[min(m["at"], len(raw))]); k = m["k"]
                if k == "pause": T += m["sec"] if P and P[-1]["k"] == "black" and abs(P[-1]["start"] - onset()) < .1 else max(0, m["sec"] - (cutat(pos)[1] if n and 0 < pos < n else .2)); continue
                e, o = entry(m, k, s["id"]); e.update(start=round(onset(), 3), m=mc)
                if k in PIC: e["key"] = m.get("key", f"{s['id']}.{i + 1}.{k}{len(P)}"); P.append(e)
                elif k == "x": X.append(e)
                else: Z.append(e)
                if "dur" in o: T += float(o["dur"])
            speak(n)
            if tx: srt.append((lt, T, tx))
            T += .42 if tx else 0
        T += .35 if s["lines"] else 0; sc.append(dict(id=s["id"], start=t0, end=T, music=s.get("music"), feel=s.get("feel")))
    P.sort(key=lambda q: q["start"]); P[0]["start"] = 0.0
    for a, b in zip(P, P[1:]): a["end"] = b["start"]
    P[-1]["end"] = T; v = np.zeros(int((T + 1) * SR), np.float32)
    for t, x in vo: i = int(t * SR); v[i:i + len(x)] += x[:len(v) - i]
    sf.write(work / "vo.wav", v, SR, subtype="FLOAT"); sec = lambda q: f"{int(q // 3600):02}:{int(q % 3600 // 60):02}:{int(q % 60):02},{int(q % 1 * 1000):03}"; out = []; j = 0
    while j < len(W):  # captions of up to 8 words, broken at real pauses
        e = j + 1
        while e < len(W) and e - j < 8 and W[e]["t"] - W[e - 1]["e"] < .45 and not (e - j > 3 and W[e - 1]["d"][-1:] in tuple(".?!")): e += 1
        for k in (1, 2, 3):  # never leave one or two words alone
            if e - j >= 7 and e + k <= len(W) and W[e + k - 1]["d"][-1:] in tuple(".?!") and all(W[z]["t"] - W[z - 1]["e"] < .45 for z in range(e, e + k)): e += k; break
        while e < len(W) and not W[e]["d"]: e += 1  # never split a number
        out.append(f"{len(out) + 1}\n{sec(W[j]['t'])} --> {sec(min(W[e - 1]['e'] + .3, W[e]['t'] if e < len(W) else 1e9))}\n{' '.join(q['d'] for q in W[j:e] if q['d'])}\n"); j = e
    (work / "captions.srt").write_text("\n".join(out)); return dict(meta=meta, dur=round(T, 3), scenes=sc, shots=P, texts=Z, sounds=X, words=W)


def angles(plan, found, limit=4.3):
    """No picture stays longer than about four seconds: a long shot gets a second angle (another clip, or closer on the same photo)."""
    out = []
    for q in plan["shots"]:
        d = q["end"] - q["start"]; F = found.get(q["key"], [])
        if q["k"] in ("s", "old"): q["clip"] = F[0] if F else None
        n = 1 if d <= limit or q.get("dur") else min(3, int(np.ceil(d / 3.6)))
        if q["k"] in ("title", "end", "d", "map", "black", "cards", "f") or (q["k"] in ("s", "old") and len(F) < 2): n = 1
        n = max(1, min(n, len(F))) if q["k"] in ("s", "old") else min(n, 2)
        W = [w["t"] - .07 for w in plan["words"] if q["start"] + 1.4 < w["t"] < q["end"] - 1.2]
        for i in range(n):
            t = q["start"] + d * i / n; t = min(W, key=lambda w: abs(w - t)) if i and W else t; r = dict(q, start=round(t, 3), sub=i)
            if i and q["k"] in ("s", "old"): r["clip"] = F[i]
            if i and out: out[-1]["end"] = r["start"]
            r["end"] = q["end"]; out.append(r)
    plan["shots"] = out; return plan
