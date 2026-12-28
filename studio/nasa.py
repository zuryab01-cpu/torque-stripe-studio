"""Finds REAL footage: NASA photos and films, and public-domain films from the Internet Archive. All free to use.
Write what you need in EPISODE/find.txt, one search per line:
photo: Columbia STS-107 crew
film: STS-107 launch
film: identifier:HSF-mov-sts107*      (a whole archive.org series)
film-id: an archive.org name, to see one film closely
python -m studio.nasa EPISODE_DIR OUT_DIR  ->  numbered sheets (photos-*.jpg, films-*.jpg) and found.txt, ready to copy into media.json"""
import io, json, re, subprocess, sys, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from . import scout
MONTH = "January February March April May June July August September October November December".split()
key = lambda s: re.sub(r"[^A-Za-z0-9_-]+", "_", s)


def js(u):
    r = scout.get(u)
    try: return r.json() if r is not None and r.ok else {}
    except ValueError: return {}


def day(s): m = re.match(r"(\d{4})-(\d\d)-(\d\d)", s or ""); return f"{MONTH[int(m[2]) - 1]} {int(m[3])}, {m[1]}" if m and m[2] != "00" else ""


def asset(i, want):
    F = [q["href"].replace("http://", "https://") for q in js(f"https://images-api.nasa.gov/asset/{urllib.parse.quote(i)}").get("collection", {}).get("items", [])]
    return next((urllib.parse.quote(f, safe=":/~%") for w in want for f in F if f.lower().endswith(w)), None)


def photos(q, n=14):
    out = []
    for it in js("https://images-api.nasa.gov/search?" + urllib.parse.urlencode(dict(q=q, media_type="image", page_size=40))).get("collection", {}).get("items", [])[:n]:
        d = it["data"][0]; u = asset(d["nasa_id"], ("~large.jpg", "~orig.jpg", "~medium.jpg")); t = next((l["href"] for l in it.get("links", []) if l.get("rel") == "preview"), None)
        if u: out.append(dict(key=key(d["nasa_id"]), url=u, credit="NASA photo" + (", " + day(d.get("date_created")) if day(d.get("date_created")) else ""), title=d.get("title", "")[:110], about=re.sub(r"\s+", " ", d.get("description", ""))[:260], small=(t or u).replace("http://", "https://")))
    return out


def item(i):
    """The best mp4 of one archive.org film."""
    J = js(f"https://archive.org/metadata/{i}"); M = J.get("metadata", {}); V = [f for f in J.get("files", []) if f["name"].lower().endswith(".mp4") and "512kb" not in f["name"].lower() and int(f.get("size", 0)) < 1.6e9]
    if not V: return None
    v = max(V, key=lambda f: (int(f.get("height") or 0), -int(f["size"]))); w = min((f for f in V if int(f.get("size", 0)) > 3e6), key=lambda f: int(f["size"]), default=v); return dict(key=key(i), look=f"https://archive.org/download/{i}/{urllib.parse.quote(w['name'])}", url=f"https://archive.org/download/{i}/{urllib.parse.quote(v['name'])}", of=str(M.get("collection", ""))[:200], credit=("NASA film" if "nasa" in (str(M.get("creator", "")) + str(M.get("collection", ""))).lower() else "Archive film") + "".join(re.findall(r"^((?:19|20)\d\d)", str(M.get("date") or M.get("year") or ""))[:1] and [", " + str(M.get("date") or M.get("year"))[:4]]), title=str(M.get("title", ""))[:110], page=f"https://archive.org/details/{i}", licence=str(M.get("licenseurl", "")) or str(M.get("rights", ""))[:120], maker=str(M.get("creator", ""))[:80])


def films(q, n=4):
    out = []
    if ":" in q or "*" in q:  # a whole archive.org series, such as identifier:HSF-mov-sts107*
        r = js("https://archive.org/advancedsearch.php?" + urllib.parse.urlencode([("q", q), ("fl[]", "identifier"), ("sort[]", "identifier asc"), ("rows", 60), ("output", "json")])); return [z for z in (item(d["identifier"]) for d in r.get("response", {}).get("docs", [])) if z]
    for it in js("https://images-api.nasa.gov/search?" + urllib.parse.urlencode(dict(q=q, media_type="video", page_size=20))).get("collection", {}).get("items", [])[:n]:
        d = it["data"][0]; u = asset(d["nasa_id"], ("~large.mp4", "~orig.mp4", "~medium.mp4", ".mp4"))
        if u: out.append(dict(key=key(d["nasa_id"]), look=asset(d["nasa_id"], ("~small.mp4", "~mobile.mp4", "~medium.mp4")) or u, url=u, credit="NASA film" + (", " + day(d.get("date_created")) if day(d.get("date_created")) else ""), title=d.get("title", "")[:110], about=re.sub(r"\s+", " ", d.get("description", ""))[:260]))
    W = " AND ".join(w for w in re.findall(r"[A-Za-z0-9-]+", q)); r = js("https://archive.org/advancedsearch.php?" + urllib.parse.urlencode([("q", f"({W}) AND mediatype:movies AND (collection:nasa OR creator:NASA OR licenseurl:*publicdomain*)"), ("fl[]", "identifier"), ("sort[]", "downloads desc"), ("rows", n), ("output", "json")]))
    return out + [z for z in (item(d["identifier"]) for d in r.get("response", {}).get("docs", [])) if z]


def frames(m, cells=21):
    """Moments of one film, each with its second: write [f: KEY@SECOND] in film.txt."""
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", m["url"]], capture_output=True, text=True, timeout=120).stdout.strip(); m["sec"] = round(float(p or 0)); out = []
    for k in range(cells if m["sec"] > 3 else 0):
        t = m["sec"] * (k + .5) / cells
        try: b = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.1f}", "-i", m["url"], "-frames:v", "1", "-vf", "scale=230:130:force_original_aspect_ratio=increase,crop=230:130", "-f", "image2pipe", "-c:v", "mjpeg", "-"], capture_output=True, timeout=90).stdout; out.append((round(t), Image.open(io.BytesIO(b)).convert("RGB")))
        except Exception: pass
    return out


if __name__ == "__main__":
    ep, O = Path(sys.argv[1]), Path(sys.argv[2]); O.mkdir(exist_ok=True); P, V = {}, {}; f1 = ImageFont.truetype("DejaVuSans.ttf", 11); f2 = ImageFont.truetype("DejaVuSans-Bold.ttf", 13)
    for ln in (ep / "find.txt").read_text().splitlines():
        k, _, q = ln.partition(":"); q = q.strip()
        if not q or ln.startswith("#"): continue
        L = photos(q) if k == "photo" else films(q) if k == "film" else [z for z in [item(q)] if z]; print(k, q, len(L), flush=True); [(P if k == "photo" else V).setdefault(m["key"], m) for m in L]; time.sleep(.5)
    def small(m):
        try: im = Image.open(io.BytesIO(scout.get(m["small"]).content)).convert("RGB"); im.thumbnail((230, 170)); m["_im"] = im
        except Exception: m["_im"] = None
    with ThreadPoolExecutor(6) as ex: list(ex.map(small, P.values()))
    A = [m for m in P.values() if m["_im"]]
    for s in range(0, len(A), 48):
        I = Image.new("RGB", (8 * 236, 6 * 206), "#111"); d = ImageDraw.Draw(I)
        for j, m in enumerate(A[s:s + 48]): x, y = j % 8 * 236, j // 8 * 206; I.paste(m["_im"], (x, y)); d.text((x + 2, y + 172), m["key"][:34], fill="#fd0", font=f1); d.text((x + 2, y + 186), m["title"][:38], fill="#ddd", font=f1)
        I.save(O / f"photos-{s // 48 + 1}.jpg", quality=80)
    with ThreadPoolExecutor(3) as ex: FR = list(ex.map(frames, V.values()))
    B = [(m, z) for m, z in zip(V.values(), FR) if z]
    for s in range(0, len(B), 4):
        I = Image.new("RGB", (7 * 234, 4 * 430), "#111"); d = ImageDraw.Draw(I)
        for r, (m, z) in enumerate(B[s:s + 4]):
            d.text((4, r * 430 + 3), f"{m['key']}   {m['title'][:80]}   {m['sec']}s   {m['credit']}", fill="#fd0", font=f2)
            for j, (t, im) in enumerate(z): x, y = j % 7 * 234, r * 430 + 22 + j // 7 * 134; I.paste(im, (x, y)); d.rectangle((x, y, x + 44, y + 15), fill="#000"); d.text((x + 3, y + 1), f"{t}s", fill="#fff", font=f1)
        I.save(O / f"films-{s // 4 + 1}.jpg", quality=80)
    (O / "found.txt").write_text(json.dumps({m["key"]: {a: b for a, b in m.items() if a not in ("_im", "small", "key")} for m in [*A, *[b[0] for b in B]]}, indent=0)); print(len(A), "photos", len(B), "films")
