"""Reads film.txt: spoken words with the picture, text and sound written right where they happen. Returns scenes, each with its words and its marks in order.

A mark belongs to the word that follows it. A shot stays on screen until the next shot mark. Alternatives are separated with |, and the finder
tries all of them. [e: awe] is only for the narrator: how the next words feel. Lines that start with == open a new scene and hold its feeling (how the narrator says it) and its music."""
import re
from pathlib import Path
MARK = re.compile(r"\[(~[\d.]+|black|[a-z]+:[^\]]*)\]")
SHOT = {"s", "old", "p", "f", "cards", "map", "black"}


def read(path):
    head, *blocks = re.split(r"^== ?", Path(path).read_text(), flags=re.M); meta = {k.strip(): v.strip() for k, v in re.findall(r"^(\w+): (.*)$", re.sub(r"^#.*$", "", head, flags=re.M), re.M)}; S = []
    for b in blocks:
        first, _, body = b.partition("\n"); o = [q.strip() for q in first.split("|")]; s = {"id": o[0], **{q.split(" ", 1)[0]: q.split(" ", 1)[1] for q in o[1:]}, "lines": []}
        for ln in filter(None, (q.strip() for q in body.split("\n"))):
            M, words, pos = [], [], 0; text = ""
            for m in MARK.finditer(ln):
                text += ln[pos:m.start()]; pos = m.end(); n = len(text.split()); q = m.group(1)
                if q[0] == "~": M.append({"k": "pause", "at": n, "sec": float(q[1:])}); continue
                k, _, v = q.partition(":"); a = [z.strip() for z in v.split("||" if k == "d" else "|")]; M.append({"k": k, "at": n, "a": a})
                if text and not text.endswith(" "): text += " "
            text += ln[pos:]; s["lines"].append({"text": re.sub(r"\s+", " ", text).strip(), "marks": M})
        S.append(s)
    return meta, S


def shots(S):
    """Every picture in order with the words spoken over it."""
    out = []
    for s in S:
        for i, l in enumerate(s["lines"]):
            w = l["text"].split(); P = [m for m in l["marks"] if m["k"] in SHOT]
            for j, m in enumerate(P): e = P[j + 1]["at"] if j + 1 < len(P) else len(w); m["key"] = f"{s['id']}.{i + 1}.{j + 1}"; out.append({"key": m["key"], "scene": s["id"], "k": m["k"], "a": m.get("a", []), "say": " ".join(w[m["at"]:e])})
    return out
