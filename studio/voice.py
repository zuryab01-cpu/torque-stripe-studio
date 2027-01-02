"""Narration. Free and offline by default (Kokoro, Apache-2.0). Drop your own recording in to replace it.

engine "gemini": an acted voice with real emotion, free with the same Gemini key (10 requests a day; a film needs 5 to 8). Each part of the film gets its own direction.
engine "kokoro": calm narrator voice, no key, no limits.
"voice: Gemini" at the top of film.txt: the acted voice, recorded on GitHub by itself. When the free takes of a day are used up, the film goes on the next day.
"voice: Vincent" at the top of film.txt: the film is recorded by hand in Voice Studio. Then no other voice is ever used; the build stops and says what is missing.
Your own recordings always win: one file per line in <episode>/voice/<scene>_<n>.wav (001-based).
Every line gets word times, so pictures and sounds can land on an exact word."""
import json, os, re, subprocess, time, urllib.request
from pathlib import Path
import numpy as np, soundfile as sf
from .config import CFG, CACHE, SR

BASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
_k = None
SAY = {}  # film.txt may hold a line such as "say: Rocha = Roacha, Ilan = Eelahn": how a name sounds. Captions keep the right spelling.


PACE = dict(hook=.93, curious=.98, tense=.94, anger=.94, dread=.86, grief=.85, hope=.94, last=.82)  # the backup voice cannot act, so at least it slows down where the story does


def spoken(t):
    for a, b in SAY.items(): t = re.sub(rf"\b{re.escape(a)}\b", b, t)
    return t


norm = lambda w: re.sub(r"[^a-z0-9']", "", w.lower())


def _model():
    global _k
    if _k is None:
        from kokoro_onnx import Kokoro
        d = CACHE / "kokoro"; d.mkdir(exist_ok=True)
        for f in ("kokoro-v1.0.onnx", "voices-v1.0.bin"):
            if not (d / f).exists():
                print("[voice] downloading", f); tmp = d / (f + ".part"); urllib.request.urlretrieve(BASE + f, tmp); tmp.rename(d / f)
        _k = Kokoro(str(d / "kokoro-v1.0.onnx"), str(d / "voices-v1.0.bin"))
    return _k


def _style():
    k = _model(); b = CFG["voice"]["blend"]; t = sum(b.values())
    return sum(k.get_voice_style(n) * (w / t) for n, w in b.items())


def _trim(a, sr, thr=0.012):
    e = np.abs(a); i = np.where(e > thr)[0]
    if len(i) == 0: return a
    return a[max(0, i[0] - int(.02 * sr)): i[-1] + int(.06 * sr)]


CHAIN = ("highpass=f=65,equalizer=f=140:t=q:w=1:g=2.2,equalizer=f=380:t=q:w=1.2:g=-1.8,equalizer=f=3300:t=q:w=1:g=2.4,"
         "equalizer=f=9500:t=h:w=2000:g=1.5,acompressor=threshold=-21dB:ratio=3:attack=6:release=120:makeup=2.5,alimiter=limit=0.89")


def polish(a, sr):
    """Broadcast-style chain: warmth, less mud, clearer consonants, even level. Returns 48 kHz mono."""
    p = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-", "-af", CHAIN, "-ar", str(SR), "-ac", "1", "-f", "f32le", "-"],
                       input=a.astype(np.float32).tobytes(), capture_output=True, check=True)
    x = np.frombuffer(p.stdout, np.float32).copy(); r = np.sqrt((x[np.abs(x) > .01] ** 2).mean() + 1e-9); x *= 10 ** (-17 / 20) / r
    return np.tanh(x * 1.02) * .97


def synth(text, speed=1.0):
    a, sr = _model().create(spoken(text), voice=_style(), speed=CFG["voice"]["speed"] * speed, lang="en-us")
    return polish(_trim(np.asarray(a, np.float32), sr), sr)


_dec = None
LEXICON = {"scobee": "S K OW B IY", "onizuka": "OW N IH Z UW K AH", "resnik": "R EH Z N IH K", "mcauliffe": "M AH K AO L IH F", "mcnair": "M AH K N EH R", "thiokol": "TH AY AH K AO L", "boisjoly": "B OW ZH AH L EY", "ebeling": "EH B AH L IH NG", "rocha": "R OW CH AH", "chawla": "CH AA V L AH", "ilan": "IY L AA N", "petr": "P IY T ER", "ginz": "G IY N T S", "krenek": "K R EH N IH K", "mier": "M IH R"}  # names the dictionary lacks; an episode adds more in "say_as"


G2P = [("tion", "SH AH N"), ("igh", "AY"), ("sch", "SH"), ("tch", "CH"), ("eau", "OW"), ("th", "TH"), ("sh", "SH"), ("ch", "CH"), ("ph", "F"), ("ck", "K"), ("wh", "W"), ("qu", "K W"), ("ng", "NG"), ("ee", "IY"), ("ea", "IY"), ("oo", "UW"), ("ou", "AW"), ("ow", "OW"), ("oa", "OW"), ("ai", "EY"), ("ay", "EY"), ("ei", "AY"), ("ie", "IY"), ("oi", "OY"), ("oy", "OY"), ("au", "AO"), ("aw", "AO"), ("er", "ER"), ("ir", "ER"), ("ur", "ER"), ("ar", "AA R"), ("or", "AO R"), ("x", "K S")]
ONE = dict(a="AE", b="B", c="K", d="D", e="EH", f="F", g="G", h="HH", i="IH", j="JH", k="K", l="L", m="M", n="N", o="AA", p="P", q="K", r="R", s="S", t="T", u="AH", v="V", w="W", x="K S", y="IY", z="Z")


def guess(w):
    """A rough pronunciation for names the dictionary lacks. Good enough to find where the word starts."""
    o = []; w = re.sub(r"(.)\1", r"\1", re.sub(r"[^a-z]", "", w)); w = w[:-1] if len(w) > 3 and w.endswith("e") else w
    while w:
        g = next(((a, b) for a, b in G2P if w.startswith(a)), (w[0], ONE[w[0]])); o.append(g[1]); w = w[len(g[0]):]
    return " ".join(o)


def number(w):
    """How a number in digits is read aloud, as words: 2010 is twenty ten, 1986 is nineteen eighty six, 126 is one hundred twenty six."""
    A = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(); T = "zero ten twenty thirty forty fifty sixty seventy eighty ninety".split(); n = int(w)
    if n < 20: return [A[n]]
    if n < 100: return [T[n // 10]] + ([A[n % 10]] if n % 10 else [])
    if 1100 <= n < 2100 and not 2000 <= n < 2010: return number(str(n // 100)) + (["hundred"] if n % 100 == 0 else (["oh"] if n % 100 < 10 else []) + number(str(n % 100)))
    k, u = next(((q, z) for q, z in ((10 ** 9, "billion"), (10 ** 6, "million"), (1000, "thousand"), (100, "hundred")) if n >= q)); return number(str(n // k)) + [u] + (number(str(n % k)) if n % k else [])


def align(x, text):
    """[(word, start, end)] using PocketSphinx forced alignment; falls back to word length if it cannot align."""
    global _dec
    words = [w for w in (norm(q) for q in re.split(r"[\s\u2014-]+", text)) if w]; dur = len(x) / SR
    try:
        from pocketsphinx import Decoder
        if _dec is None: _dec = Decoder(samprate=16000, loglevel="FATAL", bestpath=False, beam=1e-120, wbeam=1e-100, pbeam=1e-120)
        d = _dec
        for w, ph in LEXICON.items():
            if not d.lookup_word(w): d.add_word(w, ph, True)
        for w in words:
            ph = "" if d.lookup_word(w) else " ".join(d.lookup_word(z) or "" for z in number(w)).strip() if w.isdigit() else guess(w)
            if not d.lookup_word(w) and ph: d.add_word(w, ph, True)
        if all(d.lookup_word(w) for w in words):
            pcm = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-ar", "16000", "-f", "s16le", "-"], input=x.tobytes(), capture_output=True).stdout
            d.set_align_text(" ".join(words)); d.start_utt(); d.process_raw(pcm, full_utt=True); d.end_utt()
            s = [(re.sub(r"\(\d+\)", "", g.word), g.start_frame / 100, (g.end_frame + 1) / 100) for g in d.seg() if not g.word.startswith("<") and g.word != "(NULL)" and not g.word.startswith("[")]
            if [q[0] for q in s] == words: return s, True
    except Exception as e:
        print("[voice] align:", str(e)[:90])
    # estimate: share the voiced time between words by length
    f = 480; en = np.array([np.sqrt((x[i:i + f] ** 2).mean()) for i in range(0, len(x) - f, f)]); v = en > .02; tm = np.arange(len(v)) * f / SR; vt = tm[v] if v.any() else tm
    ln = np.array([len(w) + 1.6 for w in words], float); cum = np.concatenate([[0], np.cumsum(ln)]) / ln.sum(); idx = lambda q: float(vt[min(len(vt) - 1, int(q * len(vt)))])
    return [(w, idx(cum[i]), min(dur, idx(cum[i + 1]) + .01)) for i, w in enumerate(words)], False


BASE_STYLE = "A deep, warm American man in his forties telling a true story to one person across a kitchen table. Never a news reader or a trailer voice. He knows how it ends and it still hurts. Real pauses. Lets the voice drop at the end of heavy lines."
FEEL = {"hook": "Low, close and urgent, as if he can hardly believe it himself. Slows right down on the last sentence.", "curious": "Easy and curious, leaning in, a small smile in the voice while he explains how it worked.", "tense": "Quiet and tight. Each warning lands heavier than the last. Holds back anger.", "anger": "Controlled anger. Plain, hard words. Stops completely before the worst line.",
        "dread": "Almost a whisper. Slow. Breathes before each sentence, like someone watching it happen.", "grief": "Tender and heavy, close to breaking, long pauses. Says each name with care.", "hope": "Softer and warmer, relief coming in slowly, a little unsteady.", "last": "Very quiet and slow. Every word separate. Then silence."}


def _speak(text, feel, voice):
    """One acted take from the free Gemini voice. text may be a list of (words, feeling): each part is then acted in its own way. Returns samples, rate."""
    parts = [{"type": "text", "text": spoken(t), "annotations": [{"type": "speech_metadata", "style": f"{BASE_STYLE} {FEEL.get(k, k)}"}]} for t, k in (text if isinstance(text, list) else [(text, feel)])]
    import base64, io; from . import gemini; c = gemini.client(); v = voice
    try:  # voices outside the 30 basic ones have an id in the voice library
        hit = [q for q in (c.voices.list(search=voice, page_size=50).voices or []) if (q.display_name or "").lower() == voice.lower()]; v = hit[0].id if hit else voice
    except Exception as e: print("[voice] voice library:", str(e)[:80])
    last = None
    for a in range(4):
        for name in dict.fromkeys((v, CFG["voice"].get("backup", "Charon"))):
            try:
                r = c.interactions.create(model=CFG["voice"].get("model", "gemini-3.8-flash-tts"), input=[{"type": "user_input", "content": parts}], response_format={"type": "audio"}, generation_config={"speech_config": [{"voice": name}]})
                x, sr = sf.read(io.BytesIO(base64.b64decode(r.output_audio.data)), dtype="float32", always_2d=True); print(f"[voice] {name}: {len(x) / sr:.0f}s", flush=True); return x.mean(1), sr
            except Exception as e:
                last = str(e)
                if "PerDay" in last or "per day" in last.lower(): print("[voice] The free acted voice is used up for today. The parts that are recorded are kept. It goes on after midnight Pacific time.", flush=True); raise SystemExit(75)  # 75 means: go on tomorrow
                if "voice" not in last.lower(): break
        w = 25 * (a + 1); print(f"[voice] {last[:120]} (waiting {w}s)", flush=True); time.sleep(w)
    raise SystemExit("The acted voice did not answer: " + str(last)[:200])


def split(x, sr, texts):
    """Cuts one long take into its lines, always inside a real silence. Returns [(samples, pause after it in seconds)]."""
    y = polish(x, sr); w, ok = align(y, " ".join(texts)); n = [len([q for q in (norm(z) for z in re.split(r"[\s\u2014-]+", t)) if q]) for t in texts]; i = 0; B = []
    if not ok: print("[voice] could not follow every word of this take, cutting by length")
    for c in n: B.append((w[i][1], w[i + c - 1][2])); i += c
    e = np.sqrt(np.add.reduceat(y ** 2, np.arange(0, len(y), 480)) / 480); cuts = [0.0]
    for (_, a1), (b0, _) in zip(B, B[1:]):
        lo, hi = int(max(0, a1 - .9) * 100), int((b0 + .9) * 100); runs = []; st = None
        for k, q in enumerate(list(e[lo:hi] < .012) + [False]):
            if q and st is None: st = k
            if not q and st is not None: runs.append((st, k)); st = None
        runs = [r for r in runs if r[1] - r[0] >= 20]; mid = (a1 + b0) / 2 * 100 - lo; r = min(runs, key=lambda r: abs((r[0] + r[1]) / 2 - mid) - min(30, r[1] - r[0]) * .6) if runs else (mid, mid); cuts.append((lo + (r[0] + r[1]) / 2) / 100)
    cuts.append(len(x) / sr); return [(x[int(a * sr):int(b * sr)], round(nx - b1, 2) if nx else 0) for a, b, (_, b1), nx in zip(cuts, cuts[1:], B, [q[0] for q in B[1:]] + [None])]


def mend(x, sr, ep_dir, file):
    """voice-fix.txt beside film.txt: "FILE FROM TO  why". Those seconds of a recording fall silent, for a stray sound the voice made between two sentences. The length stays the same."""
    f = Path(ep_dir) / "voice-fix.txt"; k = int(.03 * sr)
    for q in f.read_text().splitlines() if f.exists() else []:
        q = q.split("#")[0].split()
        if len(q) > 2 and q[0] == file: a, b = int(float(q[1]) * sr), int(float(q[2]) * sr); x = x.copy(); g = np.zeros(b - a, np.float32); g[:k] = np.linspace(1, 0, k); g[-k:] = np.linspace(0, 1, k); x[a:b] *= g; print(f"[voice] {file}: silent from {q[1]} to {q[2]}")
    return x


def _names(meta): SAY.update(tuple(z.strip() for z in q.split("=", 1)) for q in meta.get("say", "").split(",") if "=" in q)


def part_text(scenes):
    """What the narrator reads for these scenes: names written as they sound, and the feeling in square brackets right where it changes."""
    out = []
    for s in scenes:
        for l in s["lines"]:
            w = l["text"].split()
            for m in sorted((m for m in l["marks"] if m["k"] == "e"), key=lambda m: -m["at"]): w.insert(m["at"], f"[{m['a'][0]}]")
            if l["text"]: out.append(spoken(" ".join(w)))
    return "\n\n".join(out)


def parts(ep_dir, most=2600):
    """voice.json beside film.txt says which scenes each hand recording holds. A part is right only while its text is the same: the name carries a fingerprint of the text."""
    import hashlib; D = Path(ep_dir); meta, S = story_read(D); by = {s["id"]: s for s in S}; f = D / "voice.json"; old = json.loads(f.read_text()) if f.exists() else []
    name = lambda ids: f"{ids[0]}-{hashlib.md5(part_text([by[i] for i in ids]).encode()).hexdigest()[:6]}.mp3"; ids = [s["id"] for s in S if any(l["text"] for l in s["lines"])]; at = {i: n for n, i in enumerate(ids)}
    keep = [q for q in old if all(i in at for i in q["scenes"]) and [at[i] for i in q["scenes"]] == list(range(at[q["scenes"][0]], at[q["scenes"][0]] + len(q["scenes"]))) and q["file"] == name(q["scenes"])]
    done = {i for q in keep for i in q["scenes"]}; G = []; last = None
    for i in ids:
        if i in done: last = None; continue
        if last and len(part_text([by[z] for z in G[-1] + [i]])) <= most: G[-1].append(i)
        else: G.append([i])
        last = i
    out = sorted(keep + [dict(file=name(g), scenes=g) for g in G], key=lambda q: at[q["scenes"][0]]); return out, {q["file"]: part_text([by[i] for i in q["scenes"]]) for q in out}, meta


def story_read(D):
    from . import story; meta, S = story.read(Path(D) / "film.txt"); _names(meta); return meta, S


def script(ep_dir, out):
    """python -m studio.film script EPISODE: writes voice.json and one text file for each part, ready to paste into Voice Studio."""
    P, T, _ = parts(ep_dir); (Path(ep_dir) / "voice.json").write_text("[\n " + ",\n ".join(json.dumps(q) for q in P) + "\n]\n"); out = Path(out); out.mkdir(parents=True, exist_ok=True); [q.unlink() for q in out.glob("*.txt")]
    for n, q in enumerate(P): (out / f"{n + 1:02}-{q['file'][:-4]}.txt").write_text(T[q["file"]]); print(f"[script] {n + 1}: {q['file']}, {len(T[q['file']])} letters: {' '.join(q['scenes'])}")
    print(f"[script] {len(P)} parts, {sum(map(len, T.values()))} letters, about {sum(map(len, T.values())) * 1.21:.0f} credits")


def by_hand(ep_dir):
    """A film with "voice: Vincent": every part must be there, and made from today's text. Never falls back to another voice."""
    D = Path(ep_dir); P, T, meta = parts(D); f = D / "voice.json"; listed = json.loads(f.read_text()) if f.exists() else []; miss = [q["file"] for q in P if q not in listed or not (D / "voice" / q["file"]).exists()]
    if miss: raise SystemExit(f"[voice] {meta['voice']} has not recorded yet, or the text changed: " + ", ".join(miss) + ". Run: python -m studio.film script " + str(ep_dir))
    (D / "voice" / "takes.json").write_text(json.dumps(P)); print(f"[voice] {len(P)} parts by {meta['voice']}, all there")


def takes(ep_dir):
    """Records film.txt with the free Gemini voice: one take for each stretch of the same feeling. Finished takes are kept, so it can go on tomorrow if the daily limit is reached."""
    D = Path(ep_dir) / "voice"; D.mkdir(exist_ok=True); meta, S = story_read(ep_dir)
    free = meta.get("voice", "").lower() == "free"  # "voice: free" is only for tests: the calm backup voice
    gem = meta.get("voice", "").lower() == "gemini"  # the normal choice for new films: the acted voice, without anybody
    if gem and not os.getenv("GEMINI_API_KEY"): raise SystemExit("[voice] STOPPED: this film uses the free Gemini voice, and the secret GEMINI_API_KEY is missing. No other voice is put in its place.")
    if meta.get("voice") and not free and not gem: return by_hand(ep_dir)
    if free: os.environ.pop("GEMINI_API_KEY", None)
    S = [s for s in S if any(l["text"] for l in s["lines"])]; G = []
    for s in S: G[-1].append(s) if G and G[-1][-1].get("feel") == s.get("feel") else G.append([s])
    W = lambda g: sum(len(l["text"].split()) for s in g for l in s["lines"])
    most = max(7, sum(map(W, G)) // 650 + 1)  # about four minutes each, so the voice stays steady
    while len(G) > most: k = min(range(len(G) - 1), key=lambda k: W(G[k]) + W(G[k + 1])); G[k:k + 2] = [G[k] + G[k + 1]]
    import hashlib; N = [f"take{i + 1}-{hashlib.md5(json.dumps([spoken(l['text']) for s in g for l in s['lines']]).encode()).hexdigest()[:6]}{'' if os.getenv('GEMINI_API_KEY') else 'b'}.wav" for i, g in enumerate(G)]  # a changed text gets a new recording
    (D / "takes.json").write_text(json.dumps([{"file": n, "scenes": [s["id"] for s in g]} for n, g in zip(N, G)]))
    new = 0
    for i, g in enumerate(G):
        f = D / N[i]
        if f.exists(): continue
        if new >= int(os.getenv("TAKES", 99)): raise SystemExit(f"[voice] stopped after {new} new take(s), as asked")
        new += 1
        feel = max(g, key=lambda s: W([s])).get("feel") or "tense"; print(f"[voice] take {i + 1}: {g[0]['id']} to {g[-1]['id']}, {W(g)} words, {feel}", flush=True); T = [l["text"] for s in g for l in s["lines"] if l["text"]]
        if not os.getenv("GEMINI_API_KEY"):  # no key: the calm backup voice, free and without limits
            sf.write(f, np.concatenate([np.concatenate([synth(l["text"], PACE.get(s.get("feel"), .94) * float(meta.get("speed", 1))), np.zeros(int(.45 * SR), np.float32)]) for s in g for l in s["lines"] if l["text"]]), SR, subtype="PCM_16"); continue
        x, sr = _speak([("\n\n".join(l["text"] for l in s["lines"] if l["text"]), s.get("feel") if s.get("feel") in FEEL else "tense") for s in g], feel, CFG["voice"].get("name", "Riko")); sf.write(f, x, sr, subtype="PCM_16"); time.sleep(21)  # three takes a minute are free


def perform(ep, ep_dir):
    """Records the whole script with the acted voice, one take for each stretch of the same feeling, and saves one file per line. Takes that exist are kept."""
    D = Path(ep_dir) / "voice"; L = [(s["id"], n + 1, l if isinstance(l, dict) else {"text": l}, s.get("feel") or "tense") for s in ep["scenes"] for n, l in enumerate(s.get("say", []))]
    if not L or all((D / f"{i}_{n}.wav").exists() for i, n, _, _ in L): return
    D.mkdir(parents=True, exist_ok=True); G = []
    for q in L: G[-1].append(q) if G and G[-1][-1][3] == q[3] else G.append([q])
    W = lambda g: sum(len(q[2]["text"].split()) for q in g); mx = CFG["voice"].get("takes", 8)
    while len(G) > mx: k = min(range(len(G) - 1), key=lambda k: W(G[k]) + W(G[k + 1])); G[k:k + 2] = [G[k] + G[k + 1]]
    pf = D / "pauses.json"; P = json.loads(pf.read_text()) if pf.exists() else {}
    for g in G:
        if all((D / f"{i}_{n}.wav").exists() for i, n, _, _ in g): continue
        feel = max({q[3] for q in g}, key=lambda f: W([q for q in g if q[3] == f])); T = [l.get("tts") or l["text"] for _, _, l, _ in g]; print(f"[voice] recording {g[0][0]} to {g[-1][0]}, {W(g)} words, {feel}", flush=True); x, sr = _speak("\n\n".join(T), feel, CFG["voice"].get("name", "Riko"))
        for (i, n, _, _), (z, gap) in zip(g, split(x, sr, T)): sf.write(D / f"{i}_{n}.wav", z, sr, subtype="PCM_16"); P[f"{i}_{n}"] = gap
        pf.write_text(json.dumps(P, indent=1)); time.sleep(21)  # three takes a minute are free


def hear(ep_dir):
    """Listens to every recorded take: does each word follow the script, how fast is it, and what does a second listener (free Gemini) say about names, slips and strange sounds."""
    from . import story, gemini; from google.genai import types; D = Path(ep_dir) / "voice"; meta, S = story.read(Path(ep_dir) / "film.txt"); by = {s["id"]: s for s in S}
    for t in json.loads((D / "takes.json").read_text()):
        f = D / t["file"]
        if not f.exists(): print("[hear] not recorded yet:", t["file"]); continue
        text = "\n".join(l["text"] for i in t["scenes"] for l in by[i]["lines"] if l["text"]); x, sr = sf.read(f, dtype="float32", always_2d=True); y = polish(x.mean(1), sr); w, ok = align(y, text); gap = sorted(((b[1] - a[2], a[0], b[0], round(a[2])) for a, b in zip(w, w[1:])), reverse=True)[:4]
        print(f"[hear] {t['file']}: {len(y) / SR:.0f}s, {len(w)} words, {len(w) / (len(y) / SR) * 60:.0f} a minute, every word found: {ok}, longest pauses: {[(round(g[0], 1), g[1] + ' / ' + g[2], g[3]) for g in gap]}", flush=True)
        m = subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-ac", "1", "-b:a", "48k", "-f", "mp3", "-"], capture_output=True, check=True).stdout
        q = "Listen to this narration and compare it with the script. Answer in JSON with these keys: missing_or_changed_words (list of {time, script, heard}), names (list of {name, how_it_sounds}), glitches (list of {time, what}: noises, repeats, a different voice, cut words, sudden loudness), acting (one honest sentence), usable (true or false). Script:\n" + text
        for name in gemini.MODELS["look"]:
            try: r = gemini.client().models.generate_content(model=name, contents=[q, types.Part.from_bytes(data=m, mime_type="audio/mp3")], config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0)); print("[hear]", name, r.text, flush=True); break
            except Exception as e: print("[hear]", name, str(e)[:140], flush=True)
