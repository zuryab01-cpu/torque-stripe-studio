"""The second check, done by the free Gemini alone. It looks at every picture of a film next to the words that are spoken over it, before the film is drawn,
and puts something better in the place of what does not fit. No person and no Claude is needed for it.
python -m studio.recheck film EPISODE_DIR OUT       after "studio.film plan": looks, replaces, writes picks.json, media.json and OUT/choices.json
python -m studio.recheck test EPISODE_DIR OUT KEY...   only looks and says what it thinks (to measure how good it is)
It always ends: one look at everything, one look at the other choices for what was wrong, one small new search for what is still missing. Nothing is looked at twice,
because picks.json remembers what was seen ("seen"). What stays doubtful goes into picks.json "doubts", for the short look at the end."""
import hashlib, json, os, re, subprocess, sys, time
from pathlib import Path
from . import auto, story
from .config import CACHE, ROOT
GOOD, POOR = 6, 3  # 6 and more stays, 3 and less goes, what lies between is doubtful
NEVER = {"hate", "tv", "modern", "person", "jump", "screen", "dark"}  # these go even when the subject is right
MOST = int(os.getenv("GEMINI_MOST") or 190)  # requests in one run; the free day has about 500
TIRED = 75  # the exit code for "today's free requests are used up, go on tomorrow"

ASK = """You are the strict picture editor of a documentary about: {topic}. You get {n} numbered pictures. A wide strip shows three moments of ONE clip: its start, its middle and its end. A single picture is a photo.
For every picture first say what is really there. Only then compare it with the words.
SAID is what the narrator says while this picture is on the screen. BEFORE and AFTER only help you to understand. WANTED is what the editor asked for. TIME is when this part of the story happens, when it is known. NAMED is a real person in these words. CAPTION is what the archive says about a real picture, and it is true.
"match", 0 to 10: 9 or 10 shows exactly the thing, 7 or 8 clearly belongs to it, 5 or 6 only has the right mood, 3 or 4 makes a viewer wonder why he sees this, 0 to 2 shows something else or the opposite. A symbol that every viewer understands at once is 7. Be honest: a different machine, building, job, place or number of people than the words say is 4 or less.
"problems", a list with any of these words, or empty:
"modern": something that did not exist or did not look like that in TIME: cars, clothes, phones, flat screens, computers, an e-cigarette, a face mask. Only when you can name the thing.
"hate": a swastika, Nazi or other hate symbols, or people in Nazi uniform
"tv": a TV station's logo, a news ticker, a news presenter, a reporter with a microphone, a burned-in subtitle or caption of a broadcaster
"person": the clear face of an unknown person who looks as if he were the one in NAMED, and CAPTION does not prove it
"jump": the three moments are different scenes, not one camera shot
"screen": a cartoon, a 3D animation, a green screen, a logo, a watermark, or big text that has nothing to do with the words
"happy": a cheerful advertising mood in a serious moment
"dark": so dark or blurred that a viewer cannot tell what it is
"better": three or four plain English words for a stock video search that would show SAID better. Things a camera can see, no names, no years.
Answer in JSON: {{"pictures": [{{"n": 1, "sees": "at most ten words", "match": 0, "problems": [], "better": "words"}}]}}. One entry for each picture, {n} in all.
"""


class Tired(Exception): pass


count = [0]


# ---------- looking
def grab(c, M):
    """The file of a candidate on this machine. Stock clips in their small size, real pictures as they are."""
    from . import scout, film, real; i = c["id"]
    if i[:3] in ("ph:", "fm:"):
        m = dict(M.get(c["key"]) or c, id=c["key"])
        if not m.get("url") and c.get("nasa"): from . import nasa; m["url"] = c["url"] = nasa.asset(c["nasa"], ("~large.jpg", "~orig.jpg", "~medium.jpg")) or ""
        return Path(real.fetch(m, None)) if m.get("url") or m.get("local") else None
    if i.startswith("ia:"): return Path(film.get(c["url"], CACHE / "stock" / (re.sub(r"\W", "_", i) + ".mp4"), c.get("alt")))
    p = scout.T / (re.sub(r"\W", "_", i) + ".mp4")
    if not p.exists():
        r = scout.get(c.get("small") or c["url"])
        if r is None or not r.ok: return None
        p.write_bytes(r.content)
    return p


def window(c, sec):
    """Which seconds of the file will be on the screen: (start, length). The same sum as look.source."""
    need = sec + .67
    if c["id"][:3] == "fm:": return float(c["t"]), sec * float(c.get("sp", 1))
    d = float(c.get("dur") or c.get("len") or 99)
    if c["id"][:3] == "ia:": return float(c["t"]), sec * min(1, max(.45, d / need))
    return max(0, min(c["t"] - min(1.2, need * .3), d - need - .1)), sec * (min(1, max(.5, (d - .15) / need)) if d < need + .2 else 1)


def cuts(p, a, b):
    """The seconds between a and b where the scene changes."""
    import numpy as np; a = max(0, a); g = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{a:.2f}", "-t", f"{b - a:.2f}", "-i", str(p), "-vf", "fps=5,scale=48:27,format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout, np.uint8); g = g[:len(g) // 1296 * 1296].reshape(-1, 1296).astype(int)
    return [round(a + (k + 1) / 5, 2) for k in np.where(np.abs(np.diff(g, axis=0)).mean(1) > 24)[0]] if len(g) > 1 else []


def strip(c, sec, M):
    """What a viewer will see of it: one picture of a photo, three moments of a clip. None when it cannot be had."""
    import cv2, numpy as np; from PIL import Image
    try: p = grab(c, M)
    except (SystemExit, Exception) as e: print("cannot get", c["id"], str(e)[:80], flush=True); return None
    if p is None or not p.exists(): return None
    if c["id"][:3] == "ph:":
        im = cv2.imread(str(p)); return None if im is None else auto.crop(Image.fromarray(im[..., ::-1]), 640, 360)
    a, n = window(c, sec); v = cv2.VideoCapture(str(p)); F = []
    for s in (.06, .5, .94):
        v.set(0, 1000 * (a + n * s)); ok, im = v.read()
        if ok: F.append(auto.crop(Image.fromarray(im[..., ::-1]), 400, 225))
    if not F: return None
    I = Image.new("RGB", (404 * len(F), 225), "#fff"); [I.paste(f, (404 * i, 0)) for i, f in enumerate(F)]; c["_jump"] = cuts(p, a, a + n); c["_p"] = str(p); return I


def look(topic, L, M, kind="look", per=8):
    """L: [{id, c, sec, say, ...}]. Fills in "match", "problems", "sees" and "better". Raises Tired when the free day is used up."""
    import io; from . import gemini; from concurrent.futures import ThreadPoolExecutor
    for i in range(0, len(L), per):
        with ThreadPoolExecutor(4) as ex: ims = list(ex.map(lambda q: strip(q["c"], q["sec"], M), L[i:i + per]))
        B = []
        for q, im in zip(L[i:i + per], ims):
            if im is None: q.update(match=0, problems=["missing"], sees="the file could not be loaded", better="")
            else: B.append((q, im))
        if not B: continue
        parts = []
        for n, (q, im) in enumerate(B):
            b = io.BytesIO(); im.save(b, "JPEG", quality=85); q["_im"] = im
            parts += [f"PICTURE {n + 1}. SAID: \"{q['say'] or '(silence)'}\" BEFORE: \"{q['before'][-90:]}\" AFTER: \"{q['after'][:60]}\"" + (f" WANTED: {q['want']}." if q["want"] else "") + (f" TIME: {q['time']}." if q["time"] else "") + (f" NAMED: {', '.join(q['names'])}." if q["names"] else "") + (f" CAPTION: {q['cap'][:220]}" if q["cap"] else ""), b.getvalue()]
        if count[0] >= MOST: raise Tired("the limit for one run is reached")
        try: A = gemini.ask(ASK.format(topic=topic, n=len(B)), parts, kind=kind, temperature=0); count[0] += 1
        except SystemExit as e: raise Tired(str(e)[:200])
        for a in (A.get("pictures", []) if isinstance(A, dict) else A if isinstance(A, list) else []):
            try: q = B[int(a["n"]) - 1][0]; q.update(match=float(a.get("match", 5)), problems=[z for z in (a.get("problems") or []) if isinstance(z, str)], sees=str(a.get("sees", ""))[:90], better=str(a.get("better", ""))[:60])
            except (KeyError, ValueError, TypeError, IndexError): continue
            if q["c"].get("_jump") and "jump" not in q["problems"]: q["problems"].append("jump")  # measured, not guessed
            elif "jump" in q["problems"] and q["c"]["id"][:3] != "ph:" and not q["c"].get("_jump"): q["problems"].remove("jump")
            if "person" in q["problems"] and (not q["names"] or any(auto.shows(n, q["cap"]) for n in q["names"])): q["problems"].remove("person")
        print(f"looked at {min(i + per, len(L))} of {len(L)}", flush=True); time.sleep(4)


bad = lambda q: q.get("match", 5) <= POOR or bool(NEVER & set(q.get("problems", []))) or "missing" in q.get("problems", [])
fine = lambda q: q.get("match", 0) >= GOOD and not bad(q)


# ---------- what has to be looked at
def sign(k, c, say): return hashlib.md5(json.dumps([k, c["id"], round(float(c.get("t") or 0), 1), say]).encode()).hexdigest()[:8]


def items(ep, plan=None):
    """Every picture of the film as it is now, and the marks that have none."""
    meta, S = story.read(ep / "film.txt"); raw = story.read(ep / "film.txt", raw=True)[1]; R = story.shots(raw); story.shots(S); P = json.loads((ep / "picks.json").read_text()); M = json.loads((ep / "media.json").read_text()); A, X, N = P.get("auto", {}), story.swaps(ep), auto.people(meta, raw); year = {}; now = ""
    for s in raw:
        for i, l in enumerate(s["lines"]):
            j = 0
            for m in l["marks"]:
                if m["k"] == "t" and re.search(r"\b(1[89]|20)\d\d\b", m["a"][0]): now = re.search(r"\b(1[89]|20)\d\d\b", m["a"][0])[0]
                if m["k"] in story.SHOT: j += 1; year[f"{s['id']}.{i + 1}.{j}"] = now
    said = lambda t: [n for n in N if re.search(rf"\b{re.escape(n.split()[-1])}\b", t)]; out = []; gone = []; T = {}
    for q in (plan or {}).get("shots", []): T.setdefault(q["key"], []).append(q)
    eff = {m["key"]: m for s in S for l in s["lines"] for m in l["marks"] if m.get("key")}
    for i, q in enumerate(R):
        k = q["key"]; m = eff.get(k); base = dict(key=k, n=i, kind=q["k"], say=q["say"], before=" ".join(z["say"] for z in R[max(0, i - 3):i]), after=" ".join(z["say"] for z in R[i + 1:i + 3]), want=" or ".join(([f"a photo of {q['name']}"] if q["name"] else []) + (q["a"][:2] if q["k"] in story.AUTO else [])), time=year.get(k, ""), names=said(q["say"]) or ([q["name"]] if q["name"] else []), hand=k not in A or k in X, a=q["a"], name=q["name"])
        sec = lambda j=0: (T[k][j]["end"] - T[k][j]["start"]) if len(T.get(k, [])) > j else max(1.2, len(q["say"].split()) / 2.3)
        if A.get(k, {}).get("k") == "gone": gone.append(dict(base, id=k, sec=sec())); continue
        if not m: continue
        if m["k"] == "p": z = m["a"][0]; C = [dict(id="ph:" + z, key=z)]
        elif m["k"] == "f": z, t = (m["a"][0].split("@") + ["0"])[:2]; C = [dict(id="fm:" + z, key=z, t=float(t), sp=next((a[3:] for a in m["a"] if a.startswith("sp ")), 1))]
        elif m["k"] in ("s", "old"): n = max([q.get("sub", 0) for q in T.get(k, [])] or [0]) + 1; C = [dict(c) for c in P.get("shots", {}).get(k, [])[:n]]
        else: continue
        for j, c in enumerate(C): out.append(dict(base, id=f"{k}/{j}" if j else k, sub=j, c=c, cap=caption(c, M), sec=sec(j)))
    return meta, P, M, out, gone


def caption(c, M):
    if c["id"][:3] not in ("ph:", "fm:"): return ""
    m = {**c, **M.get(c.get("key"), {})}; return " ".join(str(m.get(z) or "") for z in ("title", "about", "credit")).strip()


def test(ep, O, *keys):
    ep, O = Path(ep), Path(O); O.mkdir(parents=True, exist_ok=True); meta, P, M, L, gone = items(ep); L = [q for q in L if not keys or q["key"] in keys]; print(len(L), "pictures to look at")
    try: look(meta.get("topic", ""), L, M)
    except Tired as e: print("stopped:", e)
    (O / "judged.json").write_text(json.dumps([{k: v for k, v in q.items() if k not in ("c",) and not k.startswith("_")} | {"c": q["c"]["id"]} for q in L], indent=0)); print("requests:", count[0])


if __name__ == "__main__":
    c = sys.argv[1]; r = {"film": globals().get("film"), "test": test}[c](*sys.argv[2:]); sys.exit(r or 0)
