"""Reads film.txt: spoken words with the picture, text and sound written right where they happen. Returns scenes, each with its words and its marks in order.

A mark belongs to the word that follows it. A shot stays on screen until the next shot mark. Alternatives are separated with |, and the finder
tries all of them. [r: words | words] (or [real: words]) asks for a REAL picture (a free official photo or film) and falls back to stock.
[r: name Rick Husband | astronaut helmet] asks for a photo whose own caption names that person; the other words are used when there is none. [e: awe] is only for the narrator: how the next words feel. Lines that start with == open a new scene and hold its feeling (how the narrator says it) and its music."""
import hashlib, json, re
from pathlib import Path
MARK = re.compile(r"\[(~[\d.]+|black|[a-z]+:[^\]]*)\]")
SHOT = {"s", "old", "r", "p", "f", "cards", "map", "black"}
AUTO = ("s", "old", "r")  # the marks GitHub can fill by itself


def swaps(ep_dir):
    """swap.txt, for the last corrections. One line for each picture: "open.2.1: 3" takes picture 3 of the choice sheet, "open.2.1: old wooden door" searches again."""
    f = Path(ep_dir) / "swap.txt"; return {k.strip(): v.strip() for k, _, v in (q.partition(":") for q in f.read_text().splitlines() if ":" in q and not q.startswith("#"))} if f.exists() else {}


def sig(m, swap=""): return hashlib.md5(json.dumps([m["k"], m.get("a", []), m.get("name", ""), swap or ""]).encode()).hexdigest()[:8]


def lay(D, S):
    """Puts the automatic choices (picks.json, "auto") in place of the marks they belong to. A choice counts only while the mark still has the same words."""
    f = D / "picks.json"; A = json.loads(f.read_text()).get("auto", {}) if f.exists() else {}
    if not A: return
    W = swaps(D); shots(S)
    for s in S:
        for l in s["lines"]:
            keep = []
            for m in l["marks"]:
                c = A.get(m.get("key")) if m["k"] in AUTO else None
                if c and c["h"] == sig(m, W.get(m["key"])):
                    if c["k"] == "gone": continue  # nothing fitted: the picture before it stays on screen
                    m["k"], m["a"] = c["k"], c["a"]
                keep.append(m)
            l["marks"] = keep


def script(path):
    """film.txt, and film-2.txt right after it when there is one (a long script in two files, cut between two scenes)."""
    f = Path(path); g = f.with_name(f.stem + "-2.txt"); return f.read_text() + ("\n" + g.read_text() if g.exists() else "")


def read(path, raw=False):
    """raw: the script as it was written, without the automatic choices"""
    head, *blocks = re.split(r"^== ?", script(path), flags=re.M); meta = {k.strip(): v.strip() for k, v in re.findall(r"^(\w+): (.*)$", re.sub(r"^#.*$", "", head, flags=re.M), re.M)}; S = []
    for b in blocks:
        first, _, body = b.partition("\n"); o = [q.strip() for q in first.split("|")]; s = {"id": o[0], **{q.split(" ", 1)[0]: q.split(" ", 1)[1] for q in o[1:]}, "lines": []}
        for ln in filter(None, (q.strip() for q in body.split("\n"))):
            M, words, pos = [], [], 0; text = ""
            for m in MARK.finditer(ln):
                text += ln[pos:m.start()]; pos = m.end(); n = len(text.split()); q = m.group(1)
                if q[0] == "~": M.append({"k": "pause", "at": n, "sec": float(q[1:])}); continue
                k, _, v = q.partition(":"); k = "r" if k == "real" else k; a = [z.strip() for z in v.split("||" if k == "d" else "|")]; m2 = {"k": k, "at": n, "a": a}; M.append(m2)
                if k in AUTO and any(z.startswith("name ") for z in a): m2["name"] = next(z[5:].strip() for z in a if z.startswith("name ")); m2["a"] = [z for z in a if not z.startswith("name ")]
                if text and not text.endswith(" "): text += " "
            text += ln[pos:]; s["lines"].append({"text": re.sub(r"\s+", " ", text).strip(), "marks": M})
        S.append(s)
    if not raw: lay(Path(path).parent, S)
    return meta, S


def shots(S):
    """Every picture in order with the words spoken over it."""
    out = []
    for s in S:
        for i, l in enumerate(s["lines"]):
            w = l["text"].split(); P = [m for m in l["marks"] if m["k"] in SHOT]
            for j, m in enumerate(P): e = P[j + 1]["at"] if j + 1 < len(P) else len(w); m.setdefault("key", f"{s['id']}.{i + 1}.{j + 1}"); out.append({"name": m.get("name", ""), "key": m["key"], "scene": s["id"], "k": m["k"], "a": m.get("a", []), "say": " ".join(w[m["at"]:e])})
    return out
