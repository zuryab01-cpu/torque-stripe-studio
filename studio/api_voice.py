"""Records Vincent through the voice site's API, part by part, with the emotions of the script. GitHub only.
The key is read only from the secret VOICE_API_KEY, and it is sent only to the address in VOICE_API_URL (a repository variable).
Every finished part goes straight into the private draft EPISODE-voice, so nothing is ever paid for twice.
python -m studio.api_voice check                 does the key work, how many credits are left, is the voice there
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


def call(method, path, **k):
    """One request to the voice site. The key never follows a redirect to another address."""
    key = os.environ["VOICE_API_KEY"].strip(); last = ""
    for i in range(4):
        try: r = requests.request(method, base() + path, headers={A["header"]: A.get("prefix", "") + key, "Accept": "*/*"}, timeout=600, allow_redirects=False, **k)
        except requests.RequestException as e: last = type(e).__name__; time.sleep(10 * (i + 1)); continue
        if r.status_code in (429, 500, 502, 503, 504) and method == "GET" or r.status_code == 429: last = f"answer {r.status_code}"; time.sleep(20 * (i + 1)); continue
        return r
    stop(f"the voice site did not answer ({last}). Nothing is lost: run it again later.")


def plain(r): return re.sub(r"\s+", " ", r.text[:300]).replace(os.environ["VOICE_API_KEY"].strip(), "***")


def credits():
    """Credits left on the account, or None when the site does not say."""
    if not A["paths"].get("credits"): return None
    r = call("GET", A["paths"]["credits"])
    if r.status_code in (401, 403): stop(f"the voice site does not accept the key (answer {r.status_code}). Check VOICE_API_KEY.")
    try: J = r.json() if r.ok else {}
    except ValueError: J = {}
    def find(o, names):
        if isinstance(o, dict):
            for n in names:
                if isinstance(o.get(n), (int, float)): return o[n]
            for v in o.values():
                q = find(v, names)
                if q is not None: return q
    a, b = find(J, ["character_limit"]), find(J, ["character_count"])
    return a - b if a is not None and b is not None else find(J, ["credits", "remaining", "balance", "credits_left", "remaining_credits"])


def voice():
    """The id of the voice, found by its name unless VOICE_ID or config.json says it."""
    v = (os.getenv("VOICE_ID") or A.get("voice_id") or "").strip()
    if v: return v
    r = call("GET", A["paths"]["voices"])
    if not r.ok: stop(f"the list of voices did not open (answer {r.status_code}): {plain(r)}")
    try: J = r.json()
    except ValueError: stop("the list of voices came back in a form the studio does not know. Is VOICE_API_URL right?")
    L = J if isinstance(J, list) else next((J[k] for k in ("voices", "data", "items", "results") if isinstance(J.get(k), list)), []); want = A["voice_name"].lower(); name = lambda q: str(q.get("name") or q.get("voice_name") or q.get("title") or "")
    L = [q for q in L if isinstance(q, dict)]; hit = [q for q in L if name(q).lower() == want] or [q for q in L if name(q).lower().startswith(want.split(" - ")[0])]
    if not hit: stop(f"\"{A['voice_name']}\" is not in the list of voices of this key ({len(L)} voices). Set VOICE_ID by hand if you know it.")
    print("[voice] found:", name(hit[0])); return str(hit[0].get("voice_id") or hit[0].get("id"))


def speak(text, vid, before="", after=""):
    """One recording. The answer may be the sound itself, or JSON with the sound or its address inside."""
    b = {"text": text, "model_id": A["model"], "voice_settings": A.get("settings", {})}
    if A.get("context") and before: b["previous_text"] = before[-300:]
    if A.get("context") and after: b["next_text"] = after[:300]
    r = call("POST", A["paths"]["speak"].format(voice=vid), json=b)
    if r.status_code in (401, 403): stop(f"the voice site refused (answer {r.status_code}): {plain(r)}")
    if r.status_code == 402 or (not r.ok and re.search(r"quota|credit|balance", r.text, re.I)): stop(f"the voice site says the credits are used up: {plain(r)}")
    if not r.ok: stop(f"the voice site could not record (answer {r.status_code}): {plain(r)}")
    cost = next((float(r.headers[h]) for h in ("character-cost", "x-character-count", "x-credits-used") if re.fullmatch(r"[\d.]+", r.headers.get(h, ""))), None)
    if "json" not in r.headers.get("content-type", ""): return r.content, cost
    J = r.json(); J = J.get("data", J) if isinstance(J.get("data", J), dict) else J; s = next((J[k] for k in ("audio_base64", "audio", "audio_url", "url", "output_url") if isinstance(J.get(k), str)), "")
    if s.startswith("https://"): q = requests.get(s, timeout=600); q.raise_for_status(); return q.content, cost  # without the key
    if len(s) > 1000: return base64.b64decode(s.split(",")[-1]), cost
    stop("the voice site answered in a form the studio does not know yet. Fields: " + ", ".join(list(J)[:12]))


def gh(*a): return subprocess.run(["gh", "release", *a], capture_output=True, text=True)


def keep(ep, *files):
    """Into the private draft, at once."""
    n = f"{ep.name}-voice"
    if gh("view", n).returncode: gh("create", n, "--draft", "--title", f"{ep.name} voice", "--notes", "Recorded parts. Private. Replace any of them with a better recording under the same name.")
    r = gh("upload", n, *map(str, files), "--clobber")
    if r.returncode: stop("a finished recording could not be saved in the private draft, so nothing more is recorded: " + r.stderr[:200])


def record(ep_dir, again=()):
    """Records the missing parts. again: names of parts that must be recorded once more."""
    from . import voice as V; ep = Path(ep_dir); D = ep / "voice"; D.mkdir(exist_ok=True); lf = D / "spent.json"; B = json.loads(lf.read_text()) if lf.exists() else {"spent": 0, "parts": {}}; P, T, meta = V.parts(ep); limit = int(meta.get("credits") or A["limit"]); rate = A["credits_per_letter"]
    (ep / "voice.json").write_text("[\n " + ",\n ".join(json.dumps(q) for q in P) + "\n]\n"); miss = [q["file"] for q in P if not (D / q["file"]).exists() or q["file"] in again]
    if not miss: print("[voice] every part is recorded already, nothing to pay"); return []
    need = sum(len(T[f]) for f in miss) * rate; print(f"[voice] {len(miss)} of {len(P)} parts to record, about {need:.0f} credits. This film has used {B['spent']:.0f} of its limit of {limit}.", flush=True)
    if B["spent"] + need > limit: stop(f"this film would use about {B['spent'] + need:.0f} credits, more than its limit of {limit}. Write a line such as \"credits: 80000\" at the top of film.txt to allow more.")
    left = credits()
    if left is not None:
        print(f"[voice] credits left on the account: {left:.0f}", flush=True)
        if left < need: stop(f"about {need:.0f} credits are needed and {left:.0f} are left. Nothing was recorded.")
    vid = voice(); names = [q["file"] for q in P]; clean = lambda t: t if "v3" in A["model"] or A.get("tags") else re.sub(r"\[[a-z ]+\]\s*", "", t)
    for f in miss:
        i = names.index(f); x, cost = speak(clean(T[f]), vid, T[names[i - 1]] if i else "", T[names[i + 1]] if i + 1 < len(names) else ""); B["spent"] += cost if cost is not None else len(T[f]) * rate
        if len(x) < 4000: stop(f"{f}: the recording came back empty")
        (D / f).write_bytes(x); B["parts"][f] = {"by": "api", "voice": vid, "at": time.strftime("%Y-%m-%d %H:%M")}; lf.write_text(json.dumps(B)); keep(ep, D / f, lf); print(f"[voice] {f}: recorded, {B['spent']:.0f} credits used by this film", flush=True)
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
        M = M or WhisperModel("small.en", device="cpu", compute_type="int8"); seg, _ = M.transcribe(str(p), beam_size=3, condition_on_previous_text=False, vad_filter=True); seg = list(seg); text = " ".join(l["text"] for i in t["scenes"] for l in by[i]["lines"] if l["text"]); e, where = compare(text, " ".join(q.text for q in seg))
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True).stdout; x = np.frombuffer(raw, np.float32); hz = []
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
    """The first test after a key was saved. It records nothing and costs nothing."""
    left = credits(); print("[voice] the key works" if left is not None else "[voice] the site answered, but it does not say how many credits are left"); v = voice(); print(f"[voice] credits left: {'unknown' if left is None else round(left)}"); print(f"[voice] {A['voice_name']}: ready"); return v


if __name__ == "__main__":
    c = sys.argv[1]
    if c == "check": check()
    elif c == "record":
        ep = Path(sys.argv[2]); record(ep)
        if len(sys.argv) > 3 and sys.argv[3] == "listen":  # one second chance for a part that went wrong, inside the same limit
            from . import voice as V; V.by_hand(ep); C = listen(ep); bad = [f for f, q in C.items() if q["wrong"] > .12 or q["jumps"]]; B = json.loads((ep / "voice" / "spent.json").read_text()) if (ep / "voice" / "spent.json").exists() else {"parts": {}}; bad = [f for f in bad if B["parts"].get(f, {}).get("by") == "api" and not B["parts"][f].get("twice")]
            if bad: print("[voice] once more:", bad, flush=True); record(ep, bad); B = json.loads((ep / "voice" / "spent.json").read_text()); [B["parts"][f].update(twice=True) for f in bad]; (ep / "voice" / "spent.json").write_text(json.dumps(B)); listen(ep)
            keep(ep, ep / "voice" / "check.json", *([ep / "voice" / "spent.json"] if (ep / "voice" / "spent.json").exists() else []))
    elif c == "listen": listen(Path(sys.argv[2]))
