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
NEVER = {"hate", "tv", "modern", "person", "jump", "screen", "words", "dark"}  # these go even when the subject is right
MOST = int(os.getenv("GEMINI_MOST") or 280)  # requests in one run; the free day has about 500
TIRED = 75  # the exit code for "today's free requests are used up, go on tomorrow"

ASK = """You are the strict picture editor of a documentary about: {topic}. You get {n} numbered pictures. A wide strip shows three moments of ONE clip: its start, its middle and its end. A single picture is a photo.
For every picture first say what is really there. Only then compare it with the words.
SAID is what the narrator says while this picture is on the screen. BEFORE and AFTER only help you to understand. WANTED is what the editor asked for. TIME is when this part of the story happens, when it is known. NAMED is a real person in these words. CAPTION is what the archive says about a real picture, and it is true.
"match", 0 to 10: 9 or 10 shows exactly the thing, 7 or 8 clearly belongs to it, 5 or 6 only has the right mood, 3 or 4 makes a viewer wonder why he sees this, 0 to 2 shows something else or the opposite. A symbol that every viewer understands at once is 7. Be honest: a different machine, building, job, place or number of people than the words say is 4 or less.
"problems", a list with any of these words, or empty:
"modern": something that did not exist or did not look like that in TIME: cars, clothes, phones, flat screens, computers, an e-cigarette, a face mask. Only when you can name the thing, and then write its name into "modern_thing". A real old film is never modern. When the narrator speaks to the viewer about his own life today ("your phone", "imagine you are driving"), modern things are right.
"hate": a swastika, Nazi or other hate symbols, or people in Nazi uniform
"tv": a TV station's logo, a news ticker, a news presenter, a reporter with a microphone, a burned-in subtitle or caption of a broadcaster
"person": the clear face of an unknown person who looks as if he were the one in NAMED, and CAPTION does not prove it
"jump": the three moments are different scenes, not one camera shot
"screen": a cartoon, a 3D animation, a green screen, a logo, a watermark, or big text that has nothing to do with the words
"words": words that a viewer can read and that belong to another story: a letter to somebody else, a list for a party, the title of another film, a date or a name that is wrong here
"happy": a cheerful advertising mood in a serious moment
"dark": so dark or blurred that a viewer cannot tell what it is
"better": three or four plain English words for a stock video search that would show SAID better. Things a camera can see, no names, no years.
Answer in JSON: {{"pictures": [{{"n": 1, "sees": "at most ten words", "match": 0, "problems": [], "modern_thing": "", "better": "words"}}]}}. One entry for each picture, {n} in all.
"""


NEW = r"smart.?phone|cell.?phone|mobile phone|touch.?screen|flat.?screen|flat.?panel|\blcd\b|\bled\b|laptop|tablet|notebook computer|computer monitor|wireless|drone|e-?cig|vap(e|ing)|face mask|surgical mask|digital (display|screen|camera)|\bcnc\b|modern (car|suv|truck|vehicle|traffic|city|skyline|office|control|kitchen)|\bsuv\b|ear ?buds|selfie|solar panel|wind turbine|electric car"  # what a 1970s scene can never hold


class Tired(Exception): pass


count = [0]


# ---------- looking
def grab(c, M):
    """The file of a candidate on this machine. Stock clips in their small size, real pictures as they are."""
    from . import scout, real; i = c["id"]
    if i[:3] == "fm:": m = M.get(c["key"]) or c; return m["local"] if m.get("local") and Path(m["local"]).exists() else m.get("url")
    if i[:3] == "ph:":
        m = dict(M.get(c["key"]) or c, id=c["key"])
        if not m.get("url") and c.get("nasa"): from . import nasa; m["url"] = c["url"] = nasa.asset(c["nasa"], ("~large.jpg", "~orig.jpg", "~medium.jpg")) or ""
        return Path(real.fetch(m, None)) if m.get("url") or m.get("local") else None
    if i == "cut:film": return c["path"]
    if i.startswith("ia:"): f = CACHE / "stock" / (re.sub(r"\W", "_", i) + ".mp4"); return f if f.exists() else c["url"]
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
    if c["id"] == "cut:film": return c["t"], c["n"]
    d = float(c.get("dur") or c.get("len") or 99)
    if c["id"][:3] == "ia:": return float(c["t"]), sec * min(1, max(.45, d / need))
    return max(0, min(c["t"] - min(1.2, need * .3), d - need - .1)), sec * (min(1, max(.5, (d - .15) / need)) if d < need + .2 else 1)


def frames(src, a, n):
    """Five small pictures a second, from a file or straight from the address: a whole film is never downloaded for one look."""
    import numpy as np; r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", *(["-rw_timeout", "40000000", "-user_agent", "Mozilla/5.0"] if "://" in str(src) else []), "-ss", f"{max(0, a):.2f}", "-t", f"{n:.2f}", "-i", str(src), "-vf", "fps=5,scale=400:225:force_original_aspect_ratio=increase,crop=400:225", "-an", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, timeout=150).stdout; return np.frombuffer(r[:len(r) // 270000 * 270000], np.uint8).reshape(-1, 225, 400, 3)


def cuts(src, a, b, F=None):
    """The seconds between a and b where the scene changes."""
    import cv2, numpy as np; F = frames(src, a, b - a) if F is None else F; g = [cv2.resize(cv2.cvtColor(f, cv2.COLOR_RGB2GRAY), (48, 27), interpolation=cv2.INTER_AREA).astype(int) for f in F]
    same = lambda x, y: np.corrcoef(*(cv2.GaussianBlur(np.histogram(z, 32, (0, 256))[0].astype(np.float32).reshape(1, -1), (5, 1), 0).ravel() for z in (x, y)))[0, 1]  # turning pages or a hand in front of the lens is no cut: the light stays the same
    return [round(max(0, a) + (k + 1) / 5, 2) for k, (x, y) in enumerate(zip(g, g[1:])) if np.abs(x - y).mean() > 24 and np.abs(g[max(0, k - 1)] - g[min(len(g) - 1, k + 2)]).mean() > 24 and same(x, y) < .8]


def strip(c, sec, M):
    """What a viewer will see of it: one picture of a photo, three moments of a clip. None when it cannot be had."""
    import cv2; from PIL import Image
    try:
        p = grab(c, M)
        if not p: return None
        if c["id"][:3] == "ph:": im = cv2.imread(str(p)); return None if im is None else auto.crop(Image.fromarray(im[..., ::-1]), 640, 360)
        a, n = window(c, sec); F = frames(p, a, n)
    except (SystemExit, Exception) as e: print("cannot get", c["id"], str(e)[:80], flush=True); return None
    if not len(F): return None
    I = Image.new("RGB", (1212, 225), "#fff"); [I.paste(Image.fromarray(F[min(len(F) - 1, int(len(F) * s))]), (404 * i, 0)) for i, s in enumerate((.05, .5, .95))]; c["_jump"] = cuts(p, a, a + n, F); c["_p"] = str(p); return I


def look(topic, L, M, kind="look", per=8):
    """L: [{id, c, sec, say, ...}]. Fills in "match", "problems", "sees" and "better". Raises Tired when the free day is used up."""
    import io; from . import gemini, scout, film as _f, real as _r; from concurrent.futures import ThreadPoolExecutor  # loaded here once, before the threads start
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
        try: A = gemini.ask(ASK.format(topic=topic, n=len(B)), parts, kind=kind, temperature=0, tries=4 if kind == "look" else 2); count[0] += 1
        except SystemExit as e: raise Tired(str(e)[:200])
        for a in (A.get("pictures", []) if isinstance(A, dict) else A if isinstance(A, list) else []):
            try: q = B[int(a["n"]) - 1][0]; q.update(match=float(a.get("match", 5)), problems=[z for z in (a.get("problems") or []) if z in NEVER | {"happy"}], sees=str(a.get("sees", ""))[:90], better=str(a.get("better", ""))[:60])
            except (KeyError, ValueError, TypeError, IndexError): continue
            if q["c"].get("_jump") and "jump" not in q["problems"]: q["problems"].append("jump")  # measured, not guessed
            elif "jump" in q["problems"] and q["c"]["id"][:3] != "ph:" and not q["c"].get("_jump"): q["problems"].remove("jump")
            real = q["c"]["id"][:3] in ("ph:", "fm:"); old = q["c"]["id"][:3] == "ia:"
            if "modern" in q["problems"] and (old or re.search(r"\b(you|your|you're|today)\b", q["say"], re.I) or not (q["time"] and int(q["time"]) < 1996) or not re.search(NEW, f"{a.get('modern_thing')} {q['sees']}", re.I)):
                q["problems"].remove("modern"); q["match"] = q["match"] if old or real or re.search(r"\b(you|your|today)\b", q["say"], re.I) or not q["time"] or int(q["time"]) > 1995 else min(q["match"], 5)  # nothing was named that surely did not exist then
            if "screen" in q["problems"] and real: q["problems"].remove("screen")  # the drawings in an official film belong to the story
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
        k = q["key"]; m = eff.get(k); base = dict(key=k, n=i, kind=q["k"], say=q["say"], before=" ".join(z["say"] for z in R[max(0, i - 3):i]), after=" ".join(z["say"] for z in R[i + 1:i + 3]), want=" or ".join(([f"a photo of {q['name']}"] if q["name"] else []) + (q["a"][:2] if q["k"] in story.AUTO else [])), time=year.get(k, ""), names=said(q["say"]) or ([q["name"]] if q["name"] else []), hand=k not in A or X.get(k, "").isdigit(), a=q["a"], name=q["name"])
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


# ---------- putting better ones in their place
def moved(q, M):
    """A clip that jumps to another scene: the nearest stretch of the same film without a cut."""
    c = q["c"]; p = c.get("_p")
    if c["id"][:3] not in ("fm:", "ia:") or not p: return None
    a, n = window(c, q["sec"]); lo = max(0, a - 7); K = [lo] + cuts(p, lo, a + n + 9) + [a + n + 9]; best = None
    for x, y in zip(K, K[1:]):
        if y - x < n + .5: continue
        t = min(max(a, x + .25), y - n - .25)
        if best is None or abs(t - a) < abs(best - a): best = t
    return None if best is None or abs(best - a) < .1 else {**{k: v for k, v in c.items() if k[0] != "_"}, "t": round(best, 2), "_same": True}


def others(q, C, used, last):
    """The other choices for this place, the ones the chooser liked first."""
    out = []
    for c in sorted((c for c in C.get(q["key"], []) if isinstance(c, dict) and c.get("id")), key=lambda c: (c.get("fit", 99), -float(c.get("score", 0)))):
        t = tag(c)
        if t in q.get("tried", ()) or used.get(t, 0) >= 2 or abs(q["n"] - last.get(t, -999)) < 25: continue
        if q["name"] and c["id"][:3] == "ph:" and not auto.shows(q["name"], caption(c, {})): continue
        out.append(dict(c))
    return out


def fresh(q, used, tried):
    """A small new search with better words: Pixabay, and for a real picture Wikimedia Commons too. It needs no search line."""
    from . import scout; out = []; W = [z for z in dict.fromkeys([q.get("better", "")] + ([] if q.get("only") else list(q["a"][::-1]))) if z and len(z.split()) < 9][:2]
    if q["kind"] == "r" and q["a"]: out += [dict(id="ph:" + m["key"], w="real", score=0, **{k: m.get(k, "") for k in ("key", "url", "credit", "title", "about", "page", "licence", "maker")}) for m in auto.enough(lambda z: auto.commons(z, n=4), q["a"][0], 2, 2)[:2]]
    for w in W: out += [dict(c, w="stock", score=0) for c in scout.pixabay(w)[:4 if len(W) > 1 else 6]]
    return [c for c in {c["id"]: c for c in out}.values() if tag(c) not in tried and used.get(tag(c), 0) < 2][:6]


def tag(c): return f"{c['id']}@{int(float(c.get('t') or 0) // 4)}" if c["id"][:2] in ("ia", "fm") else c["id"]


def ready(c, sec):
    """Can it be used at all: long enough, bright enough, no cut."""
    if c["id"][:3] == "ph:": return bool(c.get("url") or c.get("nasa"))
    if c["id"][:3] in ("fm:", "ia:"): return True  # looked at when the strip is made
    try:
        if "t" not in c or "dur" not in c:
            from . import scout; p = grab(c, {}); d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)], capture_output=True, text=True).stdout or 0); c["dur"] = round(d, 1); c.setdefault("t", round(d / 2, 2))
        return auto.steady(c, sec + .6)
    except Exception as e: print("not usable", c["id"], str(e)[:60]); return False


def place(q, P, M, n):
    """Writes the winner into picks.json and media.json, in the same form as auto.choose."""
    c = q["c"]; A = P["auto"][q["key"]]; h = A["h"]; t = tag(c)
    if c["id"][:3] in ("ph:", "fm:"): M.setdefault(c["key"], {k: c[k] for k in ("url", "credit", "title", "page", "licence", "maker") if c.get(k)})
    if c["id"][:3] == "ph:":
        big = None
        if q.get("_im") is not None: f = ROOT / "work" / "face.jpg"; f.parent.mkdir(exist_ok=True); q["_im"].save(f); big = max((z for z in auto.faces(f) if z[2] > .1), key=lambda z: z[2], default=None)
        P["auto"][q["key"]] = dict(h=h, k="p", a=[c["key"], "in" if big else ("left", "arc", "right", "up", "in")[n % 5], f"{big[0]:.2f} {max(.2, min(.7, .25 + .34 * big[1])):.2f}" if big else ".5 .45"], tag=t)
    elif c["id"][:3] == "fm:": P["auto"][q["key"]] = dict(h=h, k="f", a=[f"{c['key']}@{float(c['t']):g}", ".5"], tag=t)
    else: P["auto"][q["key"]] = dict(h=h, k="old" if q["kind"] == "old" else "s", a=q["a"], tag=t); P["shots"][q["key"]] = [{**{k: c[k] for k in ("id", "title", "page", "small", "url", "maker", "license", "score", "t") if k in c}, "dur": c.get("dur") or c.get("len"), "ok": True}]


def choices(ep, O):
    """All numbered choices of this film: from the last choice sheets or from the last finished film, whichever is newer."""
    f = O / "choices.json"; return json.loads(f.read_text()) if f.exists() else {}


def film(ep, O):
    ep, O = Path(ep), Path(O); O.mkdir(parents=True, exist_ok=True); plan = json.loads((ROOT / "work" / ep.name / "plan.json").read_text()); meta, P, M, L, gone = items(ep, plan); topic = meta.get("topic") or meta.get("title", ""); C = choices(ep, O); SEEN = P.setdefault("seen", {}); used, last = {}, {}; waits = False
    for q in L: q["sig"] = sign(q["key"], q["c"], q["say"]); t = tag(q["c"]); used[t] = used.get(t, 0) + 1; last[t] = q["n"]
    X = {k for k, v in story.swaps(ep).items() if v.isdigit()}; new = [q for q in L if q["sig"] not in SEEN and q["key"] not in X]; gone = [q for q in gone if q["key"] not in X and "gone:" + q["key"] not in SEEN]; say = dict(seen=len(new), good=0, swapped=0, filled=0, left_out=0, doubtful=0)
    print(f"[recheck] {len(L)} pictures, {len(new)} to look at, {len(gone)} empty places", flush=True)
    try: look(topic, new, M)
    except Tired as e: print("[recheck] stopped:", e, flush=True); waits = "limit for one run" not in str(e)
    done = [q for q in new if "match" in q]; say["unseen"] = len(new) - len(done)
    if waits and len(new) - len(done) > max(8, .1 * len(L)):  # keep what was seen, go on tomorrow
        for q in done: q["sig"] in SEEN or (bad(q) or not fine(q)) or SEEN.__setitem__(q["sig"], [q["match"], q["sees"]])
        dump(ep, P, M); print("[recheck] today's free requests are used up. The film goes on tomorrow by itself."); return TIRED
    D = P["doubts"] = {k: v for k, v in P.get("doubts", {}).items() if k in {q["key"] for q in L} and k not in {q["key"] for q in done} and k not in X}; P["flags"] = [f for f in P.get("flags", []) if f["key"] not in {q["key"] for q in done} or f["key"] == "sound" or "easy to recognise" in f["why"]]
    for q in done:
        if fine(q): SEEN[q["sig"]] = [q["match"], q["sees"]]; say["good"] += 1
    weak = [q for q in done if not fine(q)]
    for q in [q for q in weak if q.get("sub")]:  # the second angle of a long picture: just leave it away
        weak.remove(q); F = P["shots"].get(q["key"], []); keep = [c for c in F if c["id"] != q["c"]["id"]]
        if keep and not q["hand"]: P["shots"][q["key"]] = keep
    for q in [q for q in weak if q["hand"]]: weak.remove(q); SEEN[q["sig"]] = [q["match"], q["sees"]]; D[q["key"]] = dict(why=why(q), how=3 if bad(q) else 2, hand=True)
    for q in weak + gone: q["tried"] = {tag(q["c"])} if "c" in q else set(); q["best"] = q if "match" in q else None
    for n, step in enumerate(("the other choices", "a new search")):
        todo = []
        open_ = [q for q in weak + gone if not (q["best"] and fine(q["best"]))]
        for q in sorted(open_, key=lambda q: (q["best"] or {"match": 0})["match"]):
            if n == 0: m = moved(q, M) if "c" in q and "jump" in q.get("problems", []) else None; cand = ([m] if m else []) + others(q, C, used, last)
            else: cand = fresh(q, used, q["tried"]); C.setdefault(q["key"], []).extend({k: v for k, v in c.items() if k != "about"} for c in cand)
            got = 0
            for c in cand:
                if got >= (3 if n == 0 else 4) or not ready(c, q["sec"]): continue
                got += 1; q["tried"].add(tag(c)); todo.append(dict({k: v for k, v in q.items() if k not in ("match", "problems", "sees", "better", "best", "c", "tried", "_im")}, id=f"{q['key']}#{n}{got}", c=c, cap=caption(c, M), of=q))
        print(f"[recheck] {step}: {len(todo)} for {len(open_)} places", flush=True)
        try: look(topic, todo, M)
        except Tired as e: print("[recheck] no more looks today:", e, flush=True)
        for z in todo:
            q = z["of"]
            if "match" not in z: continue
            for c in C.get(q["key"], []):
                if c["id"] == z["c"]["id"]: c["m"] = z["match"] if not NEVER & set(z["problems"]) else 0; c.update({a: z["c"][a] for a in ("t", "dur") if a in z["c"] and a not in c})
            if not q.get("better"): q["better"] = z.get("better", "")
            if bad(z): continue
            if q["best"] is None or bad(q["best"]) and z["match"] >= 4 or z["match"] > q["best"]["match"] + (0 if fine(z) else 1): q["best"] = z
    stay = 0; empty = {g["key"] for g in gone} | {k for k, v in P["auto"].items() if v["k"] == "gone"}; order = {q["key"]: i for i, q in enumerate(sorted(L + gone, key=lambda q: q["n"]))}
    for i, q in enumerate(sorted(weak + gone, key=lambda q: q["n"])):
        b = q["best"]; k = q["key"]; was = "c" in q
        if b is not None and b is not q and used.get(tag(b["c"]), 0) < 2 and q["n"] - last.get(tag(b["c"]), -999) >= 25 or b is not None and b is not q and b["c"].get("_same"):
            b["c"].pop("_same", None); place(b, P, M, i); t = tag(b["c"]); used[t] = used.get(t, 0) + 1; last[t] = q["n"]; say["swapped" if was else "filled"] += 1; empty.discard(k); SEEN[sign(k, b["c"], q["say"])] = [b["match"], b["sees"]]
            if not fine(b): D[k] = dict(why=why(b), how=2)
        elif was:
            ugly = NEVER & set(q["problems"]) or "missing" in q["problems"] or q["match"] <= 2; prev = [z for z in L if z["n"] < q["n"] and z["key"] not in empty][-2:]; long = sum(z["sec"] for z in prev[-1:]) + q["sec"] > 9 or not prev
            if bad(q) and ugly and prev: P["auto"][k] = dict(h=P["auto"][k]["h"], k="gone", a=[]); P["shots"].pop(k, None); empty.add(k); say["left_out"] += 1; SEEN["gone:" + k] = [0, ""]; D[k] = dict(why=f"Nothing fitted here, so the picture before it stays ({why(q)})", how=2 if not long else 3) if long else D.pop(k, None) or D.get(k) or dict(why="Nothing fitted, so the picture before it stays.", how=1)
            else: D[k] = dict(why=why(q), how=3 if bad(q) else 2); SEEN[q["sig"]] = [q["match"], q["sees"]]
        else:
            SEEN["gone:" + k] = [0, ""]; prev = [z for z in L if z["n"] < q["n"]][-1:]; long = prev and prev[0]["sec"] > 8; D[k] = dict(why="Nothing fitted here, so the picture before it stays" + (f" for {prev[0]['sec']:.0f} seconds." if long else "."), how=2 if long else 1)
    P["flags"] = [f for f in P["flags"] if f["key"] not in {q["key"] for q in gone}]  # those places were handled just now
    for k in [k for k, v in D.items() if v is None]: D.pop(k)
    live = {q["sig"] for q in L}; say["doubtful"] = sum(v["how"] > 1 for v in D.values()); say["requests"] = count[0]; P["recheck"] = {**say, "swaps_all": P.get("recheck", {}).get("swaps_all", 0) + say["swapped"], "filled_all": P.get("recheck", {}).get("filled_all", 0) + say["filled"]}
    (O / "choices.json").write_text(json.dumps({k: [{a: b for a, b in c.items() if a[0] != "_"} for c in L] for k, L in C.items()})); dump(ep, P, M)
    (O / "recheck.json").write_text(json.dumps([dict(key=q["key"], say=q["say"], was=(q["c"]["id"] if "c" in q else ""), sees=q.get("sees", ""), match=q.get("match"), problems=q.get("problems"), now=(q["best"]["c"]["id"] if q["best"] and q["best"] is not q else ""), now_sees=(q["best"]["sees"] if q["best"] and q["best"] is not q else ""), now_match=(q["best"]["match"] if q["best"] and q["best"] is not q else "")) for q in weak + gone], indent=0))
    print("[recheck] done:", say, flush=True)


def why(q): return f"It shows: {q['sees'].rstrip(' .')}" + (f". Problem: {', '.join(z for z in q['problems'] if z in NEVER | {'happy', 'missing'})}" if set(q["problems"]) & (NEVER | {"happy", "missing"}) else "") + "."


def dump(ep, P, M):
    for f, o in (("picks.json", P), ("media.json", M)): (ep / f).write_text(json.dumps(o, indent=0, ensure_ascii=False) + "\n")


# ---------- after the film is drawn
def known(ep, plan):
    """The places whose pictures were all found good, and what was already said about the others in an earlier report."""
    meta, P, M, L, gone = items(ep, plan); SEEN = P.get("seen", {}); no = {q["key"] for q in L if SEEN.get(sign(q["key"], q["c"], q["say"]), [0])[0] < GOOD} | set(P.get("doubts", {})); return {q["key"] for q in L} - no, P.get("told", {})


def second(ep, plan, L, near, film):
    """What the quick model doubts is shown once to the better free one (Flash, about 20 requests a day). Only what it doubts too stays on the list."""
    if not L or not os.getenv("GEMINI_API_KEY"): return L
    meta, P, M, I, gone = items(ep, plan); by = {q["key"]: q for q in I}; T = []
    for g in L[:32]:
        s = near(g["key"]); q = by.get(s["key"])
        if q is None or any(z in " ".join(g["why"]) for z in ("easy to recognise", "stays for")): continue
        T.append(dict({k: q[k] for k in ("before", "after", "want", "time", "names", "cap", "say")}, c=dict(id="cut:film", path=str(film), t=s["start"] + .1, n=max(.5, s["end"] - s["start"] - .2)), sec=0, g=g))
    try: look(meta.get("topic", ""), T, M, kind="write")
    except Tired as e: print("[recheck] no better eye today:", e, flush=True)
    drop = [id(t["g"]) for t in T if fine(t) and t["match"] >= 7 and "happy" not in t["problems"]]; print(f"[recheck] the better eye looked at {sum('match' in t for t in T)} doubts and cleared {len(drop)}", flush=True)
    for t in T:
        if "match" in t and id(t["g"]) not in drop: t["g"]["why"] = [why(t)]; t["g"]["how"] = 3 if bad(t) else 2
    return sorted((g for g in L if id(g) not in drop), key=lambda g: -g["how"])


def sheet(rows, C, M, path, mm):
    """The one sheet for the short check: each doubtful place with the picture of now and the numbered others."""
    from PIL import Image, ImageDraw, ImageFont; f = ImageFont.truetype("DejaVuSans-Bold.ttf", 15); g = ImageFont.truetype("DejaVuSans.ttf", 14); w, h, n = 262, 147, 6; I = Image.new("RGB", (w * n, (h + 46) * len(rows)), "#111"); d = ImageDraw.Draw(I)
    for r, (q, s, im, say) in enumerate(rows):
        y = r * (h + 46); d.text((4, y + 3), f"{q['key']}   {mm(s['start'])}   SAID: {say[:130]}", fill="#fff", font=f); d.text((4, y + 23), ("DOUBT: " + " ".join(q["why"]))[:200], fill="#fb0", font=g); I.paste(Image.fromarray(im).resize((w - 4, h)), (0, y + 44)); d.rectangle((0, y + 44, 48, y + 64), fill="#a00"); d.text((5, y + 46), "NOW", fill="#fff", font=f); x = 1; now = (s.get("clip") or {}).get("id") or ("ph:" if s["k"] == "p" else "fm:") + str((s.get("a") or [""])[0]).split("@")[0]
        L = [(j, c) for j, c in enumerate(C.get(q["key"], [])) if c.get("id") and c["id"] != now and c.get("m", 5) > 2]
        for j, c in sorted(L, key=lambda z: (-z[1].get("m", 5), z[1].get("fit", 99), z[0])):
            if x >= n: break
            if "t" not in c and c["id"][:3] != "ph:": continue
            i = strip(dict(c), 2, M)
            if i is None: continue
            i = i.crop((404, 0, 804, 225)) if i.width > 1000 else i; I.paste(i.resize((w - 4, h)), (x * w, y + 44)); d.rectangle((x * w, y + 44, x * w + 28, y + 64), fill="#000"); d.text((x * w + 7, y + 46), str(j + 1), fill="#0f0", font=f); x += 1
    I.save(path, quality=80); return path


def told(K):
    """What the machine did by itself, in a few plain lines for the report."""
    r = K.get("recheck")
    if not r: return []
    return ["", "## What Gemini did by itself", "", f"- looked at {r['seen']} pictures beside their words: {r['good']} were fine", f"- put a better one in {r['swapped']} places and filled {r['filled']} empty ones", f"- left {r['left_out']} out because nothing fitted"] + ([f"- {r['unseen']} pictures were not looked at, the free requests of today were used up"] if r.get("unseen") else [])


def test(ep, O, *keys):
    ep, O = Path(ep), Path(O); O.mkdir(parents=True, exist_ok=True); meta, P, M, L, gone = items(ep); L = [q for q in L if not keys or q["key"] in keys]; print(len(L), "pictures to look at")
    try: look(meta.get("topic", ""), L, M)
    except Tired as e: print("stopped:", e)
    (O / "judged.json").write_text(json.dumps([{k: v for k, v in q.items() if k not in ("c",) and not k.startswith("_")} | {"c": q["c"]["id"]} for q in L], indent=0)); print("requests:", count[0])


if __name__ == "__main__":
    c = sys.argv[1]; r = {"film": film, "test": test}[c](*sys.argv[2:]); sys.exit(r or 0)
