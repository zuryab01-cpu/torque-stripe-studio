"""Records Vincent through the voice site's API, part by part, with the emotions of the script. GitHub only.
The key is read only from the secret VOICE_API_KEY, and it is sent only in the header, only to the address in config.json (or the repository variable VOICE_API_URL).
Every finished part goes straight into the private draft EPISODE-voice, so nothing is ever paid for twice.
python -m studio.api_voice check                 does the key work, how many credits are left by our own count (free)
python -m studio.api_voice try FILE              records the short text in FILE and measures it (costs its letters)
python -m studio.api_voice record EPISODE_DIR    records the parts that are missing
python -m studio.api_voice listen EPISODE_DIR    compares every recording with the script (Whisper, free, on GitHub)"""
import base64, difflib, json, os, re, subprocess, sys, time
from pathlib import Path
import requests
from .config import CFG
A = CFG["voice_api"]


class Stop(SystemExit): pass


def stop(why): raise Stop("[voice] STOPPED: " + why)


def base():
    u = (os.getenv("VOICE_API_URL") or A.get("url") or "").strip().rstrip("/")
    if not u: stop("the web address of the voice API is not set. Put it under Settings > Secrets and variables > Actions > Variables, with the name VOICE_API_URL.")
    if not u.startswith("https://"): stop("VOICE_API_URL must start with https://")
    if not (os.getenv("VOICE_API_KEY") or "").strip(): stop("the voice key is missing. Save it under Settings > Secrets and variables > Actions > Secrets, with the name VOICE_API_KEY.")
    return u


def secret():
    """The key without the things that get pasted along with it: spaces, quotes, the word Bearer."""
    q = "\"'` \n\t"; return re.sub(r"^(authorization:?\s*)?(bearer\s+)?", "", (os.getenv("VOICE_API_KEY") or "").strip(q), flags=re.I).strip(q)


def call(method, path, **k):
    """One request to the voice site. The key goes only into the header, never into an address, and it never follows a redirect."""
    key = secret(); last = ""
    for i in range(4):
        try: r = requests.request(method, base() + path, headers={A["header"]: A.get("prefix", "") + key, "Accept": "*/*"}, timeout=600, allow_redirects=False, **k)
        except requests.RequestException as e: last = type(e).__name__; time.sleep(10 * (i + 1)); continue
        if r.status_code in (429, 500, 502, 503, 504) and method == "GET" or r.status_code == 429: last = f"answer {r.status_code}"; time.sleep(20 * (i + 1)); continue
        return r
    stop(f"the voice site did not answer ({last}). Nothing is lost: run it again later.")


def plain(r): return re.sub(r"\s+", " ", r.text[:300]).replace(secret(), "***")


def credits():
    """Credits left by our own count: the balance written in config.json minus everything that was charged since then. The site has no page for this."""
    B = A["balance"]; n = float(B["credits"]); D = Path("/tmp/account"); D.mkdir(exist_ok=True); gh("download", "voice-account", "-D", str(D), "--clobber")
    return n - sum(q["cost"] for f in D.glob("*.json") for q in json.loads(f.read_text()) if q["at"] > B["seen"])


def charged(name, cost, task):
    """Every charge goes on the account list, in a private draft, one file for each film."""
    D = Path("/tmp/account"); D.mkdir(exist_ok=True); f = D / f"{name}.json"; L = json.loads(f.read_text()) if f.exists() else []; L.append(dict(at=time.strftime("%Y-%m-%d %H:%M", time.gmtime()), cost=cost, task=task)); f.write_text(json.dumps(L)); keep("voice-account", f)


def voice():
    v = (os.getenv("VOICE_ID") or A.get("voice_id") or "").strip()
    if not v: stop(f"the id of \"{A['voice_name']}\" is not set. In Voice Studio, press the copy icon beside the voice and write the id into config.json at \"voice_id\".")
    return v


def answer(r):
    try: J = r.json()
    except ValueError: J = {}
    if r.status_code == 401: stop(f"the voice site does not accept the key: {plain(r)}. Check the secret VOICE_API_KEY.")
    if r.status_code in (402, 403): stop(f"the voice site refused: {plain(r)}")
    return J


def order(text, vid, model="", stability=None):
    """Starts one recording and returns its number. From here on it is paid for, so the number is kept."""
    m = model or A["model"]; b = {"text": text, "voice_id": vid, "provider": A["provider"], "company": "elevenlabs", "model_id": m, "callback_url": A["callback_url"], **A["settings"][m]}
    if stability is not None: b["stability"] = stability
    r = call("POST", "/lab.php", json=b); J = answer(r); t = J.get("task_id") or (J.get("data") or {}).get("task_id") if isinstance(J.get("data", {}), dict) else J.get("task_id")
    if not r.ok or not J.get("success", True) or not t: stop(f"the voice site did not take the text (answer {r.status_code}): {plain(r)}")
    return int(t)


def fetch(task):
    """Waits for a recording and returns (the sound, what it cost)."""
    for i in range(150):
        r = call("GET", f"/status.php?task_id={task}"); J = answer(r); s = J.get("status")
        if s == "completed":
            x = call("GET", f"/download.php?id={task}")
            if x.ok and len(x.content) > 4000: return x.content, float(J.get("cost_charged") or 0)
            stop(f"recording {task} is finished but did not download (answer {x.status_code}). It is paid and kept: start the film again.")
        if s == "failed": raise RuntimeError(str(J.get("error_details") or J.get("message") or "no reason given")[:200])
        if not r.ok: stop(f"recording {task}: {plain(r)}")
        time.sleep(4 if i < 20 else 10)
    stop(f"recording {task} is still waiting at the voice site. It is kept: start the film again later.")


def gh(*a): return subprocess.run(["gh", "release", *a], capture_output=True, text=True)


def keep(n, *files):
    """Into a private draft, at once."""
    n = n if isinstance(n, str) else f"{n.name}-voice"
    if gh("view", n).returncode: gh("create", n, "--draft", "--title", n.replace("-voice", " voice"), "--notes", "Private. Kept by the studio, so nothing is paid for twice.")
    r = gh("upload", n, *map(str, files), "--clobber")
    if r.returncode: stop("a finished recording could not be saved in the private draft, so nothing more is recorded: " + r.stderr[:200])


def record(ep_dir, again=()):
    """Records the missing parts. again: names of parts that must be recorded once more."""
    from . import voice as V; ep = Path(ep_dir); D = ep / "voice"; D.mkdir(exist_ok=True); lf = D / "spent.json"; B = json.loads(lf.read_text()) if lf.exists() else {"spent": 0, "parts": {}}; P, T, meta = V.parts(ep); limit = int(meta.get("credits") or A["limit"]); rate = A["credits_per_letter"]
    (ep / "voice.json").write_text("[\n " + ",\n ".join(json.dumps(q) for q in P) + "\n]\n"); miss = [q["file"] for q in P if not (D / q["file"]).exists() or q["file"] in again]
    if not miss: print("[voice] every part is recorded already, nothing to pay"); return []
    if not A.get("on"): stop(f"{len(miss)} of {len(P)} recordings are not in the private draft {ep.name}-voice yet: {', '.join(miss)}. Record them in Voice Studio, put them there under these names, and start the film again (ci/auto.txt: \"{ep.name} film\"). No other voice is ever used in their place.")
    need = sum(len(T[f]) for f in miss) * rate; print(f"[voice] {len(miss)} of {len(P)} parts to record, about {need:.0f} credits. This film has used {B['spent']:.0f} of its limit of {limit}.", flush=True)
    if B["spent"] + need > limit: stop(f"this film would use about {B['spent'] + need:.0f} credits, more than its limit of {limit}. Write a line such as \"credits: 80000\" at the top of film.txt to allow more.")
    base(); vid = voice(); left = credits(); print(f"[voice] credits left by our count: {left:.0f}", flush=True)
    if left - need < A["floor"]: stop(f"about {need:.0f} credits are needed and {left:.0f} are left. {A['floor']} always stay untouched. Nothing was recorded.")
    clean = lambda t: t if "v3" in A["model"] else re.sub(r"\[[a-z ]+\]\s*", "", t)
    for f in miss:
        W = B.setdefault("waiting", {})
        for a in range(3):
            t = W.get(f)
            if not t: t = W[f] = order(clean(T[f]), vid); lf.write_text(json.dumps(B)); keep(ep, lf)
            try: x, cost = fetch(t); break
            except RuntimeError as e: W.pop(f); print(f"[voice] {f}: the site could not record it: {e}", flush=True); time.sleep(20 * (a + 1))
        else: stop(f"{f}: the voice site failed three times. The finished parts are kept.")
        W.pop(f); cost = cost or float(-(-len(clean(T[f])) * 12 // 10)); B["spent"] += cost; (D / f).write_bytes(x); B["parts"][f] = {"by": "api", "voice": vid, "at": time.strftime("%Y-%m-%d %H:%M"), "cost": cost, "twice": f in again}; lf.write_text(json.dumps(B)); keep(ep, D / f, lf); charged(ep.name, cost, t); print(f"[voice] {f}: recorded for {cost:.0f} credits, {B['spent']:.0f} for this film", flush=True)
    return miss


SMALL = {"ok": "okay", "mr": "mister", "dr": "doctor", "vs": "versus"}


def words(t):
    t = re.sub(r"\[[a-z ]+\]", " ", t.lower()).replace("%", " percent"); t = re.sub(r"(\d),(\d)", r"\1\2", t); W = [w for w in (re.sub(r"[^a-z0-9']", "", q).strip("'") for q in re.split(r"[\s\u2014-]+", t)) if w]; return [SMALL.get(w, w) for w in W]


def digits(W): return [w for w in W if not re.search(r"\d", w) and w not in NUM]


NUM = set("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred thousand million billion first second third fourth fifth sixth seventh eighth ninth tenth and oh".split())


def compare(script, heard):
    """How much of the script is missing or different, and where. Numbers are left out: they are written in too many ways."""
    a, b = digits(words(script)), digits(words(heard)); bad = []; n = 0
    for op, i, j, k, l in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal": continue
        x, y = " ".join(a[i:j]), " ".join(b[k:l])
        if x and y and difflib.SequenceMatcher(None, x.replace(" ", ""), y.replace(" ", "")).ratio() > .6: continue  # the same sound, spelled in another way
        n += max(j - i, l - k); bad.append((max(j - i, l - k), f"\"{x or '(nothing)'}\" was heard as \"{y or '(nothing)'}\""))
    return n / max(1, len(a)), [t for s, t in sorted(bad, reverse=True) if s >= 2][:6]


def listen(ep_dir):
    """Writes voice/check.json: for each part the share of wrong words, the places, and jumps of the pitch."""
    import numpy as np, soundfile as sf; from . import voice as V, story; from faster_whisper import WhisperModel
    ep = Path(ep_dir); D = ep / "voice"; meta, S = story.read(ep / "film.txt"); V._names(meta); by = {s["id"]: s for s in S}; f = D / "check.json"; C = json.loads(f.read_text()) if f.exists() else {}; M = None
    for t in json.loads((D / "takes.json").read_text()):
        p = D / t["file"]; mark = f"{p.stat().st_size}"
        if C.get(t["file"], {}).get("size") == mark: continue
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True).stdout; x = V.mend(np.frombuffer(raw, np.float32).copy(), 16000, ep, t["file"])  # ffmpeg opens the file, so a new version of the listener's own reader cannot stop a film
        M = M or WhisperModel("small.en", device="cpu", compute_type="int8"); seg, _ = M.transcribe(x, beam_size=3, condition_on_previous_text=False, vad_filter=True); seg = list(seg); text = " ".join(l["text"] for i in t["scenes"] for l in by[i]["lines"] if l["text"]); e, where = compare(text, " ".join(q.text for q in seg))
        hz = []
        for q in seg:
            y = x[int(q.start * 16000):int(q.end * 16000)]; h = [pitch(y[i:i + 1024]) for i in range(0, len(y) - 1024, 1600)]; h = [v for v in h if v]; hz.append((q.start, float(np.median(h)) if len(h) > 4 else 0, q.text.strip()))
        mid = float(np.median([h for _, h, _ in hz if h] or [0])); jump = [f"at {s:.0f}s the voice jumps to another pitch: \"{w[:60]}\"" for s, h, w in hz if mid and h > 1.55 * mid]
        C[t["file"]] = dict(size=mark, wrong=round(e, 3), where=where, jumps=jump[:4], seconds=round(len(x) / 16000), ok=e < .06 and not jump); print(f"[listen] {t['file']}: {100 * e:.1f}% of the words differ", where[:3], jump[:2], flush=True)
    f.write_text(json.dumps(C, indent=1)); return C


def pitch(y):
    """The pitch of a short piece, or 0 when nobody speaks."""
    import numpy as np; y = y - y.mean()
    if np.sqrt((y ** 2).mean()) < .01: return 0
    a = np.fft.irfft(np.abs(np.fft.rfft(y, 2048)) ** 2)[:320]; k = 40 + int(a[40:260].argmax()); return 16000 / k if a[k] > .45 * a[0] else 0


def check():
    """The first test after a key was saved. It records nothing and costs nothing: it asks for a recording that does not exist."""
    raw, k = os.getenv("VOICE_API_KEY") or "", secret(); ask = lambda h: requests.get(base() + "/status.php?task_id=1", headers=h, timeout=60); n, w = ask({}), ask({A["header"]: A.get("prefix", "") + "wrong"})
    print(f"[voice] without a key the site says: {n.status_code} {plain(n)}; with a wrong key: {w.status_code} {plain(w)}"); print("[voice] the saved key:", "pasted with extra signs, which are left out," if raw != k else "clean,", "has a space or line break inside," if re.search(r"\s", k) else "one piece,", "looks like a web address" if "://" in k else "looks like a Google key" if k.startswith(("AIza", "AQ.")) else "looks like an ElevenLabs key" if k.startswith("sk_") else "looks like a key", "but is very short" if len(k) < 16 else "")
    r = call("GET", "/status.php?task_id=1"); answer(r); print(f"[voice] the key works (answer {r.status_code}: {plain(r)})"); print(f"[voice] credits left by our count: {credits():.0f}"); print("[voice] voice id:", "set" if (os.getenv("VOICE_ID") or A.get("voice_id")) else "NOT SET YET")


def level(x, sr=16000):
    import numpy as np; n = sr // 10; e = np.sqrt((x[:len(x) // n * n].reshape(-1, n) ** 2).mean(1)) if len(x) >= n else np.zeros(1); e = e[e > .01]; return round(20 * float(np.log10(np.sqrt((e ** 2).mean()))), 1) if len(e) else -99


def trial(f):
    """FILE: the first line "try MODEL STABILITY", then the text. Says what was heard, how high and how loud each sentence is. The sound goes into the private draft voice-tests."""
    import numpy as np; from faster_whisper import WhisperModel
    head, _, text = Path(f).read_text().partition("\n"); w = head.split(); text = text.strip(); vid = voice(); left = credits(); need = len(text) * 1.2
    if left - need < A["floor"]: stop("not enough credits for a test")
    t = order(text, vid, w[1] if len(w) > 1 else "", float(w[2]) if len(w) > 2 else None)
    try: x, cost = fetch(t)
    except RuntimeError as e: stop(f"the test recording failed: {e}")
    p = Path(f"/tmp/test-{t}.mp3"); p.write_bytes(x); charged("tests", cost, t); keep("voice-tests", p); print(f"[try] {' '.join(w[1:])}: {len(text)} letters, {cost:.0f} credits, test-{t}.mp3 in the private draft voice-tests")
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True).stdout; y = np.frombuffer(raw, np.float32); seg, _ = WhisperModel("small.en", device="cpu", compute_type="int8").transcribe(str(p), beam_size=3, condition_on_previous_text=False, word_timestamps=True); seg = list(seg); heard = " ".join(q.text.strip() for q in seg); e, where = compare(text, heard)
    print(f"[try] {len(y) / 16000:.1f} seconds, {100 * e:.1f}% of the words differ {where}"); print("[try] spoken tags:", [g for g in re.findall(r"\[([a-z ]+)\]", text) if g in heard.lower() and g not in re.sub(r"\[[a-z ]+\]", "", text.lower())] or "none")
    for q in seg:
        z = y[int(q.start * 16000):int(q.end * 16000)]; h = [v for v in (pitch(z[i:i + 1024]) for i in range(0, len(z) - 1024, 800)) if v]; print(f"[try] {q.start:5.1f}s  pitch {np.median(h) if h else 0:4.0f} Hz  loudness {level(z)} dB  {q.text.strip()}")


if __name__ == "__main__":
    c = sys.argv[1]
    if c == "check": check()
    elif c == "try": trial(sys.argv[2])
    elif c == "record":
        ep = Path(sys.argv[2]); record(ep)
        if len(sys.argv) > 3 and sys.argv[3] == "listen":  # one second chance for a part that went wrong, inside the same limit
            from . import voice as V; V.by_hand(ep); C = listen(ep); bad = [f for f, q in C.items() if q["wrong"] > .12 or q["jumps"]]; B = json.loads((ep / "voice" / "spent.json").read_text()) if (ep / "voice" / "spent.json").exists() else {"parts": {}}; bad = [f for f in bad if B["parts"].get(f, {}).get("by") == "api" and not B["parts"][f].get("twice")]
            if bad: print("[voice] once more:", bad, flush=True); record(ep, bad); listen(ep)
            keep(ep, ep / "voice" / "check.json", *([ep / "voice" / "spent.json"] if (ep / "voice" / "spent.json").exists() else []))
    elif c == "listen": listen(Path(sys.argv[2]))
    elif c == "acted":  # the free Gemini voice: a take in which words are missing or changed is recorded once more, and the better one stays
        from . import voice as V; ep = Path(sys.argv[2]); D = ep / "voice"; C = listen(ep); f = D / "check.json"; now = [t["file"] for t in json.loads((D / "takes.json").read_text())]
        for n in [n for n in now if C.get(n, {}).get("wrong", 0) > .05 and not C[n].get("twice")][:2]:
            old, was = (D / n).read_bytes(), C[n]; (D / n).unlink(); print("[voice] once more:", n, flush=True)
            try: V.takes(ep); new = listen(ep)[n]; better = new["wrong"] < was["wrong"]
            except SystemExit: better = False
            if not better: (D / n).write_bytes(old); new = was
            C = json.loads(f.read_text()); C[n] = {**new, "twice": True}; f.write_text(json.dumps(C, indent=1))
        f.write_text(json.dumps({k: {**v, "ok": v["wrong"] < .05, "jumps": []} for k, v in json.loads(f.read_text()).items() if k in now}, indent=1))  # an actor may change his pitch
