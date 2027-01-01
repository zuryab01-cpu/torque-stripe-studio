"""Writes youtube.txt: titles, description, chapters and every credit the licences ask for.
python -m studio.pack content/episodes/003-dont-launch"""
import json, re, sys
from pathlib import Path
from .config import ROOT


BEFORE = ["Watch the film once from start to finish.", "Upload it as Private or Unlisted first. Wait until YouTube's own check is done, and make it public only when it says there are no issues.", "Choose one of the three thumbnails.", "Upload captions.srt under Subtitles, English.", "Under Altered content, answer for the narration and the stock scenes the way YouTube asks.", "This story is about real deaths, and the families may watch it. Keep the comments kind."]


def credits(L):
    """One line for each musician instead of one for each track, so a long film stays under the 5,000 characters YouTube allows."""
    G = {}
    for c in dict.fromkeys(L):
        m = re.match(r"""^(["'])(.+)\1 (?:by )?(.+)$""", c); G.setdefault(m[3] if m else c, []).append(f'"{m[2]}"' if m else None)
    return [f"{', '.join(v)} by {k}" if v[0] else k for k, v in G.items()]


def text(ep, P):
    M = json.loads((ep / "media.json").read_text()); MU = {**json.loads((ROOT / "content" / "music.json").read_text()), **(json.loads((ep / "music.json").read_text()) if (ep / "music.json").exists() else {})}; PK = json.loads((ep / "picks.json").read_text())["shots"]; A = json.loads((ep / "about.json").read_text()); t = lambda s: f"{int(s // 60)}:{int(s % 60):02}"; real, old, stock = {}, {}, {}
    for q in P["shots"]:
        for i in ([q["a"][0]] if q["k"] == "p" else [q["a"][0].split("@")[0]] if q["k"] == "f" else q["a"][0].split() if q["k"] == "cards" else []): real[i] = M[i]
        c = q.get("clip")
        if c: (old if c["id"].startswith("ia:") else stock)[c["id"]] = next(r for L in PK.values() for r in L if r["id"] == c["id"])
    by = {s["id"]: s["start"] for s in P["scenes"]}; ch = [f"{t(0 if i == 0 else by[k])} {n}" for i, (k, n) in enumerate(A["chapters"].items())]; mu = list(dict.fromkeys(s["music"] for s in P["scenes"] if s.get("music") in MU))
    out = ["TITLE", A["titles"][0], "", "OTHER TITLES TO TEST", *A["titles"][1:], "", "DESCRIPTION (copy everything from here down to TAGS)", A["about"], "", *ch, "", "SOURCES", *A["sources"], "", "MUSIC", *credits([MU[m]["credit"] for m in mu]), "", "REAL FILM AND PHOTOS (public domain): " + ", ".join(dict.fromkeys(m[1] if (m := re.search(r"Photo by ([^,]+)", v.get("credit", ""))) else re.sub(r"( (photo|film|satellite image)s?)?(, .*)?$", "", v.get("credit", "")).replace("Real ", "") for i, v in real.items() if "CC BY" not in v.get("credit", "") and i != "gauge")), "", *(["ARCHIVE FILM: public domain, from the Prelinger Archives at archive.org", *[f"{r['title']}: {r['page']}" for r in old.values()], ""] if old else []), "OTHER FOOTAGE AND SOUND EFFECTS: Mixkit (mixkit.co)" + "".join(n for i, n in (('"pb:', ", Pixabay (pixabay.com)"), ('"px:', ", Pexels (pexels.com)")) if i in json.dumps(PK)) + ", sfx-kit by Wyzowl", "", "TAGS", ", ".join(A["tags"]), "", "BEFORE YOU PUBLISH", *["- " + x for x in A.get("before", BEFORE)], "", "LIST OF THE REAL PICTURES (for your records, not for YouTube)", ", ".join(real)]
    size = lambda: len("\n".join(out[out.index("DESCRIPTION (copy everything from here down to TAGS)") + 1:out.index("TAGS")]).strip())
    if old and size() > 4900:  # these films are public domain and need no credit: a long list moves to the end, under the part for YouTube
        i = out.index("ARCHIVE FILM: public domain, from the Prelinger Archives at archive.org"); L = out[i + 1:i + 1 + len(old)]; out[i:i + 1 + len(old)] = ["ARCHIVE FILM: public domain, from archive.org"]; out += ["", "ARCHIVE FILMS USED (for your records, not for YouTube)", *L]
    n = size(); print("description:", n, "characters", "TOO LONG for YouTube" if n > 5000 else "", file=sys.stderr)
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    ep = Path(sys.argv[1]); P = json.loads((ROOT / "work" / ep.name / "plan.json").read_text()); s = text(ep, P); (ROOT / "work" / ep.name / "youtube.txt").write_text(s); print(s)
