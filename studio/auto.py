"""The autopilot: fills every picture and sound mark of film.txt by itself, and says at the end what a person should look at.
python -m studio.auto gate  EPISODE_DIR               is the script finished, checked and complete?
python -m studio.auto find  EPISODE_DIR OUT real|old|stock|sounds     one search each, side by side on GitHub
python -m studio.auto choose EPISODE_DIR FOUND OUT    looks at everything that was found and decides (picks.json, media.json, sounds.json)
python -m studio.auto check EPISODE_DIR OUT           looks at the finished film: report.md with the few spots worth a look
Rules: real public-domain pictures first, stock only where it shows the words, no picture more than twice, nothing dark, never a stock face beside a real name,
and a photo of a named person only when its own caption says so. What stays doubtful is left out and listed."""
import io, json, os, re, subprocess, sys, time, urllib.parse
from pathlib import Path
from . import story
KINDS = {"ph": "photo", "fm": "film", "ia": "old film"}
W = lambda s: {re.sub(r"(ing|es|s)$", "", w) for w in re.findall(r"[a-z]{3,}", s.lower())} - {"the", "and", "with", "from", "close", "slow", "motion", "man", "woman", "for", "old", "real", "photo", "film", "picture"}
squash = lambda s: re.sub(r"[^a-z ]", "", s.lower()).strip()


# ---------- what is asked for
def people(meta, S):
    """The real names in this film: the line "people:", the names in [r: name ...], and title cards such as [t: Rodney Rocha / engineer]."""
    N = {n.strip() for n in meta.get("people", "").split(",") if n.strip()}
    for s in S:
        for l in s["lines"]:
            for m in l["marks"]:
                if m.get("name"): N.add(m["name"])
                if m["k"] == "t" and "/" in m["a"][0]: n = m["a"][0].split("/")[0].strip(); N |= {n} if re.fullmatch(r"[A-Z][\w'.-]+( [A-Z][\w'.-]*){1,3}", n) and not re.match(r"(January|February|March|April|May|June|July|August|September|October|November|December|Space|Kennedy|Johnson|Gulf|Port|New|North|South|Deepwater|Cape|Camp|Fort|Mission|Control|Building|Launch)\b", n) else set()
    for s in S:
        for l in s["lines"]: N |= {" ".join(z) for z in re.findall(r"\b([A-Z][a-z]+)(?: [A-Z]\.)? ([A-Z][a-z]{2,}[a-zA-Z]*)\b", l["text"]) if z[0] in FIRST}
    N = {re.sub(r"^(General|Captain|Colonel|Major|Admiral|Doctor|Dr\.?|Senator|Judge|Mr\.?|Mrs\.?|Congressman|President) ", "", n) for n in N}; return sorted(n for n in N if " " in n)


FIRST = set("James John Robert Michael William David Richard Joseph Thomas Charles Christopher Daniel Matthew Anthony Mark Donald Don Steven Steve Paul Andrew Joshua Kenneth Ken Kevin Brian George Edward Ed Ronald Ron Timothy Tim Jason Jeffrey Jeff Ryan Jacob Gary Nicholas Eric Jonathan Stephen Larry Justin Scott Brandon Benjamin Ben Samuel Sam Gregory Greg Frank Alexander Raymond Ray Patrick Pat Jack Dennis Jerry Tyler Aaron Jose Adam Nathan Henry Douglas Doug Zachary Peter Kyle Walter Harold Carl Arthur Roger Keith Jeremy Terry Lawrence Sean Christian Albert Joe Ethan Austin Jesse Willie Billy Bryan Bruce Jordan Ralph Roy Randy Eugene Wayne Louis Russell Bobby Philip Phil Johnny Bob Bill Jim Tom Mike Dan Dave Rick Fred Chuck Gus Tony Al Alan Allan Allen Glenn Howard Stanley Leonard Ernest Earl Curtis Norman Martin Marvin Vincent Clarence Wyman Dewey Karl Chad Caleb Doug Shane Adam Blair Mary Patricia Jennifer Linda Elizabeth Barbara Susan Jessica Sarah Karen Lisa Nancy Betty Sandra Margaret Ashley Kimberly Emily Donna Michelle Carol Amanda Melissa Deborah Stephanie Dorothy Rebecca Sharon Laura Cynthia Kathleen Kate Amy Angela Shirley Anna Brenda Pamela Pam Emma Nicole Helen Samantha Katherine Christine Debra Rachel Carolyn Janet Catherine Maria Heather Diane Ruth Julie Joan Joyce Judith Judy Virginia Eva Danielle Roxanne Martha Marilyn Betty Laurie Frances Alice Jean Ann Anne Rosa Rodney Kalpana Laurel Ilan Natalie Keisha Tammy".split())


def wants(ep):
    """Every picture mark that GitHub has to fill, with what is said over it and the real names near it. Marks that already have a fitting choice are skipped."""
    ep = Path(ep); meta, S = story.read(ep / "film.txt", raw=True); Q = story.shots(S); f = ep / "picks.json"; P = json.loads(f.read_text()) if f.exists() else {}; A, hand = P.get("auto", {}), P.get("shots", {}); X = story.swaps(ep); N = people(meta, S); out = []; marks = {m["key"]: m for s in S for l in s["lines"] for m in l["marks"] if m.get("key")}
    said = lambda t: [n for n in N if re.search(rf"\b{re.escape(n)}\b", t) or re.search(rf"\b{re.escape(n.split()[-1])}\b", t)]
    cards = {}
    for s in S:
        for i, l in enumerate(s["lines"]):
            cur = None
            for m in l["marks"]:
                if m.get("key"): cur = m["key"]
                if m["k"] == "t": cards[cur or f"{s['id']}.{i + 1}.1"] = [n for n in N if n in m["a"][0]]
    for i, q in enumerate(Q):
        if q["k"] not in story.AUTO: continue
        x = X.get(q["key"], ""); h = story.sig(marks[q["key"]], x); same = q["key"] in A and A[q["key"]]["h"] == h
        if same or (q["key"] in hand and q["key"] not in A): continue
        near = [z["say"] for z in Q[max(0, i - 1):i + 2] if z["key"].rsplit(".", 1)[0] == q["key"].rsplit(".", 1)[0]]
        r = dict(q, n=i, h=h, swap=x, names=sorted({*([q["name"]] if q["name"] else []), *said(q["say"]), *cards.get(q["key"], [])}), near=sorted({n for t in near for n in said(t)}), sec=max(1.2, len(q["say"].split()) / 2.3))
        if x and not x.isdigit(): r["a"] = [x]
        if not r["a"]: r["a"] = [q["name"]]; r["only"] = True  # nothing but a name: stock can never show it
        out.append(r)
    return meta, S, Q, out


def gate(ep):
    """A film starts only from a finished script whose facts were checked."""
    ep = Path(ep); bad = []; f = ep / "film.txt"; meta, S = story.read(f, raw=True); ids = [s["id"] for s in S]; J = lambda n: json.loads((ep / n).read_text()) if (ep / n).exists() else {}
    if meta.get("status", "").lower() != "ready": bad.append("The top of film.txt has no line \"status: ready\".")
    if not meta.get("checked"): bad.append("Nobody has signed the facts. After every fact was compared with its source, write \"checked: NAME, DATE\" at the top of film.txt.")
    if not (ep / "sources.md").exists(): bad.append("sources.md is missing: every fact with its link.")
    if not meta.get("title"): bad.append("The line \"title:\" is missing.")
    if not meta.get("voice"): bad.append("The line \"voice: Gemini\" is missing (the free voice that records itself; \"voice: Vincent\" is recorded by hand).")
    for i in ("title", "end"): bad += [] if i in ids else [f"The scene \"== {i}\" is missing."]
    bad += [f"The scene \"{s['id']}\" needs \"| dur 6\"." for s in S if s["id"] in ("title", "end") and "dur" not in s] + [f"The scene name \"{i}\" is used twice." for i in {i for i in ids if ids.count(i) > 1}]
    mu = {**json.loads(Path("content/music.json").read_text()), **J("music.json")}; bad += [f"The music \"{s['music']}\" in scene \"{s['id']}\" is not in content/music.json." for s in S if s.get("music") and s["music"] not in mu and s["music"] not in ("composed dread", "none")]
    risky = sorted({s["music"] for s in S if s.get("music") in mu and mu[s["music"]].get("from") != "YouTube Audio Library"}); bad += [f"This music can get a copyright claim on YouTube: {', '.join(risky)}. Use only tracks from the YouTube Audio Library (see CLAUDE.md, Music)."] if risky else []
    M = J("media.json"); bad += [f"The picture \"{k}\" is not in media.json." for k in sorted({i for s in S for l in s["lines"] for m in l["marks"] if m["k"] in ("p", "f", "cards") for i in ([m["a"][0].split("@")[0]] if m["k"] != "cards" else m["a"][0].split())} - set(M))]
    left = re.findall(r"\[(?!~)[^\]]*$|\{[^}]*\}|TODO|\?\?\?", "\n".join(q for q in story.script(f).splitlines() if not q.startswith("#")), re.M); bad += [f"Something unfinished is still in the script: {left[0][:60]}"] if left else []
    n = sum(len(l["text"].split()) for s in S for l in s["lines"]); print(f"{ep.name}: {n} words, about {n / 135:.0f} minutes, {len(story.shots(S))} pictures")
    if bad: print("NOT STARTED:\n- " + "\n- ".join(bad)); raise SystemExit(1)
    print("The script is complete.")


# ---------- searching
def fname(c): return re.sub(r"[^A-Za-z0-9]+", "_", f"{c['id']}_{c.get('t', 0):g}")[:90] + ".jpg"


def save(R, O, name):
    """Candidates and one small picture of each, for the job that decides."""
    from PIL import Image; (O / "im").mkdir(parents=True, exist_ok=True)
    for L in R.values():
        for c in L:
            im = c.pop("_im", None); c["im"] = fname(c)
            if im is not None and not (O / "im" / c["im"]).exists(): (im if isinstance(im, Image.Image) else Image.fromarray(im)).convert("RGB").save(O / "im" / c["im"], quality=80)
    (O / f"{name}.json").write_text(json.dumps(R)); print(name, sum(map(len, R.values())), "candidates for", len(R), "marks", flush=True)


GOV = r"nasa|fedflix|prelinger|national.?archives|us.?gov|u\.?s\.? (coast guard|navy|army|air force|department|government|geological|chemical)|usnationalarchives|coast.?guard|chemical safety|csb|department of|noaa|usgs|fema|\bepa\b|\bntsb\b|transportation safety|atomic energy|bureau of|library.?of.?congress"


def commons(q, media="bitmap", n=8):
    """Free official photos and films from Wikimedia Commons, only those in the public domain, with the caption of the source."""
    from . import scout; r = scout.get("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(dict(action="query", format="json", generator="search", gsrsearch=f"filetype:{media} {q}", gsrnamespace=6, gsrlimit=n, prop="imageinfo", iiprop="url|size|mime|extmetadata", iiurlwidth=500))); out = []
    try: P = r.json().get("query", {}).get("pages", {}).values() if r is not None and r.ok else []
    except ValueError: P = []
    for p in sorted(P, key=lambda p: p.get("index", 99)):
        i = (p.get("imageinfo") or [{}])[0]; x = {k: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", str(v.get("value", "")))).strip() for k, v in i.get("extmetadata", {}).items()}; lic = (x.get("License", "") + " " + x.get("LicenseShortName", "")).lower()
        if not i.get("url") or not re.search(r"\bpd\b|pd-|public domain|cc0", lic): continue
        if media == "bitmap" and (i.get("width", 0) < 900 or i.get("mime") not in ("image/jpeg", "image/png", "image/tiff")): continue
        who = x.get("Artist", "")[:70]; d = re.search(r"\b(19|20)\d\d\b", x.get("DateTimeOriginal", "") or x.get("DateTime", "")); org = next((v for k, v in {"coast guard": "U.S. Coast Guard", "navy": "U.S. Navy", "nasa": "NASA", "ntsb|transportation safety": "NTSB", "noaa": "NOAA", "chemical safety": "U.S. Chemical Safety Board", "army": "U.S. Army", "air force": "U.S. Air Force", "geological": "USGS", "epa|environmental protection": "EPA", "department of energy": "U.S. Department of Energy", "national archives|nara": "National Archives"}.items() if re.search(k, (who + " " + x.get("Credit", "") + " " + lic).lower())), "Public domain")
        out.append(dict(key=re.sub(r"[^A-Za-z0-9_-]+", "_", re.sub(r"\.\w+$", "", p["title"][5:]))[:60], url=re.sub(r"/\d+px-", "/1920px-", i["thumburl"]) if i.get("width", 0) > 2600 and re.search(r"/\d+px-", i.get("thumburl", "")) else i["url"], small=i.get("thumburl") or i["url"], look=i["url"], bytes=i.get("size", 0), credit=f"{org} {'photo' if media == 'bitmap' else 'film'}" + (f", {d[0]}" if d else ""), title=p["title"][5:][:110], about=x.get("ImageDescription", "")[:400], page=i.get("descriptionurl", ""), licence="Public domain (Wikimedia Commons)", maker=who))
    return out


def fewer(q):
    """The search words, then fewer of them: the archives find nothing when one word of many is missing."""
    w = [z for z in re.findall(r"[A-Za-z0-9.'-]+", q) if z.lower() not in ("a", "an", "the", "of", "in", "on", "at", "and", "with", "from", "by", "for", "to", "close", "up", "real", "photo", "film", "picture")]; return list(dict.fromkeys(z for z in (" ".join(w), " ".join(w[:4]), " ".join(w[:3]), " ".join(w[:2])) if z.count(" ") or z == " ".join(w)))


def enough(f, q, n, least=4):
    out = {}
    for z in fewer(q):
        for m in f(z): out.setdefault(m["key"], m)
        if len(out) >= least: break
    return list(out.values())[:n + 4]


def nasa_photos(q, n=8):
    """NASA photos with their captions. The big picture is looked up later, only for the ones that are used."""
    from . import nasa; out = []
    for it in nasa.js("https://images-api.nasa.gov/search?" + urllib.parse.urlencode(dict(q=q, media_type="image", page_size=n))).get("collection", {}).get("items", [])[:n]:
        d = it["data"][0]; t = next((l["href"] for l in it.get("links", []) if l.get("rel") == "preview"), None); day = nasa.day(d.get("date_created"))
        if t: out.append(dict(key=nasa.key(d["nasa_id"]), nasa=d["nasa_id"], url="", small=t.replace("http://", "https://"), credit="NASA photo" + (", " + day if day else ""), title=d.get("title", "")[:110], about=re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", d.get("description", "")))[:400], page=f"https://images.nasa.gov/details/{urllib.parse.quote(d['nasa_id'])}", licence="Public domain (NASA)", maker="NASA"))
    return out


def shows(n, t):
    """Does the caption name this person? First and last name together, in either order."""
    P = squash(n).split(); t = " " + squash(t.replace("-", " ").replace("_", " ")) + " "
    return bool(re.search(rf" {re.escape(P[0])} (\w+ ){{0,2}}{re.escape(P[-1])} ", t) or re.search(rf" {re.escape(P[-1])} {re.escape(P[0])} ", t))


def real(ep, meta, Q, minutes=60):
    """Real photos and films for the marks: NASA, Wikimedia Commons, the Internet Archive, and what find.txt names."""
    from concurrent.futures import ThreadPoolExecutor; import numpy as np; from PIL import Image; from . import scout, nasa, archive
    end = time.time() + 60 * minutes; P, V = {}, {}; F = [ln.strip() for ln in (ep / "find.txt").read_text().splitlines() if ln.strip() and not ln.startswith("#")] if (ep / "find.txt").exists() else []; ask = {}
    for ln in F:
        k, _, q = ln.partition(":"); q = q.strip()
        if k == "photo": ask.setdefault(q, 14)
    for q in Q:
        if q["k"] == "r":
            for z in ([q["name"]] if q["name"] else []) + q["a"][:2]: ask.setdefault(z, 8)
    space = bool(re.search(r"nasa|space|shuttle|apollo|orbit|astronaut|satellite", (meta.get("topic", "") + " " + meta.get("title", "")).lower()))  # NASA knows nothing about other stories, except from above
    for n, (q, k) in enumerate(ask.items()):
        L = (enough(lambda z: nasa_photos(z, k), q, k) if space else []) + enough(lambda z: commons(z, n=k), q, k); [P.setdefault(m["key"], m) for m in L]
        if n % 10 == 0: print("photos", n, "/", len(ask), q[:50], len(P), flush=True)
    films = [ln.partition(":")[::2] for ln in F if ln.startswith("film")]; films += [("film", z) for z in dict.fromkeys([meta.get("topic", "").split(",")[0]] + [q["a"][0] for q in Q if q["k"] == "r" and not q["name"]][:25]) if z]
    ln_named = lambda q, F: any(q == z.partition(":")[2].strip() for z in F); named = set()
    for k, q in films:
        if time.time() > end - 60 * minutes * .55 or len(V) >= 60: print("enough films"); break
        q = q.strip(); L = [z for z in [nasa.item(q)] if z] if k == "film-id" else nasa.films(q, 3) if ":" in q else enough(lambda z: nasa.films(z, 3), q, 6, 2) + enough(lambda z: commons(z, "video", 4), q, 6, 2)
        for m in L:
            if k in ("film-id", "film") and ln_named(q, F): named.add(m["key"])
            if m["key"] not in V and (re.search(r"public.?domain", str(m.get("licence", "")), re.I) and k == "film-id" or re.search(GOV, " ".join(str(m.get(z, "")) for z in ("maker", "of", "credit", "page", "licence")), re.I)): V[m["key"]] = m
        if k == "film-id" and L and L[0]["key"] not in V: print("left out, not clearly public domain:", q, L[0].get("maker"), L[0].get("licence"))
        print(k, q[:60], len(V), flush=True)
    for ln in F:  # an official file by its own address:  film-url: https://... | U.S. Chemical Safety Board, 2007 | what it shows
        k, _, q = ln.partition(":")
        if k in ("film-url", "photo-url"): z = [v.strip() for v in q.split("|")] + ["", ""]; key = re.sub(r"[^A-Za-z0-9_-]+", "_", Path(urllib.parse.urlparse(z[0]).path).stem)[:50]; (V if k == "film-url" else P)[key] = dict(key=key, url=z[0], look=z[0], small=z[0], credit=z[1], title=z[2], about=z[2], page=z[0], licence="named by hand in find.txt", maker=z[1])
    def small(m):
        try: m["_im"] = Image.open(io.BytesIO(scout.get(m["small"]).content)).convert("RGB")
        except Exception: m["_im"] = None
    with ThreadPoolExecutor(6) as ex: list(ex.map(small, P.values()))
    A = [m for m in P.values() if m["_im"] is not None and min(m["_im"].size) > 60]; print(len(A), "photos", len(V), "films", flush=True); E = []
    for i in range(0, len(A), 48): E.append(scout.eimg([np.asarray(crop(m["_im"])) for m in A[i:i + 48]]))
    E = np.concatenate(E) if E else np.zeros((0, 512)); R = {}
    for q in Q:
        t = scout.etext([f"a photo of {a}" for a in q["a"]]); s = (E @ t.T).max(1) if len(A) else np.zeros(0); need = W(" ".join(q["a"])) | W(q["say"]); L = []
        for m, v in zip(A, s):
            cap = m["title"] + " " + m["about"]; hit = len(W(q["a"][0]) & W(cap)) / max(1, len(W(q["a"][0]))); proof = bool(q["name"]) and shows(q["name"], cap)
            if q["k"] != "r" and hit < .6: continue
            L.append(dict(id="ph:" + m["key"], score=round(float(v) + .05 * hit + (.3 if proof else 0) + .01 * len(need & W(cap)), 4), hit=round(hit, 2), _im=np.asarray(crop(m["_im"])), lum=round(float(np.asarray(m["_im"].convert("L")).mean()) / 255, 3), **{k: m.get(k, "") for k in ("key", "url", "nasa", "credit", "title", "about", "page", "licence", "maker")}))
        L.sort(key=lambda c: -c["score"]); R[q["key"]] = L[:7 if q["k"] == "r" else 2]
    G = {}
    def bring(m):
        if time.time() > end: return None
        p = scout.T / f"fm_{re.sub(r'[^A-Za-z0-9]', '_', m['key'])}{Path(urllib.parse.urlparse(m['look']).path).suffix or '.mp4'}"
        try:
            with __import__("requests").get(m["look"], stream=True, timeout=60, headers=scout.UA) as r:
                if not r.ok or int(r.headers.get("content-length") or 0) > 7e8: return None
                with open(p, "wb") as f: [f.write(b) for b in r.iter_content(1 << 20)]
            return p
        except Exception as e: print("no film", m["key"], str(e)[:80]); return None
    B = list(V.values())
    with ThreadPoolExecutor(3) as ex:
        for m, p in zip(B, ex.map(bring, B)):
            if p is None: continue
            try: z = archive.look(p)
            except Exception as e: print("cannot look", m["key"], str(e)[:80]); continue
            if z: G[m["key"]] = dict(E=z[0], cuts=z[1], bw=z[2], title=m["title"], url=m["url"], file=p); print("film", len(G), m["key"][:40], len(z[0]), "s", flush=True)
    if G:
        both = {**archive.moments(G, [q for q in Q if q["k"] == "r" and not q.get("only")], keep=5)}; mine = {k: v for k, v in G.items() if k in named}
        if mine: both.update(archive.moments(mine, [q for q in Q if q["k"] != "r"], keep=2))
        for k, L in both.items():
            for c in L: m = V[c["id"][3:]]; archive.still(c, G[m["key"]]["file"]); R[k].append({**c, "id": "fm:" + m["key"], **{z: m.get(z, "") for z in ("key", "credit", "title", "about", "page", "licence", "maker")}, "hit": round(len(W(m["title"] + " " + m.get("about", "")) & W(" ".join(q for w in Q if w["key"] == k for q in w["a"]))) / 4, 2)})
    return R


def crop(im, w=320, h=180, fy=.42):
    """The part of a picture that fits the film's shape."""
    a, b = im.size; z = max(w / a, h / b); im = im.resize((max(w, round(a * z)), max(h, round(b * z)))); x, y = (im.width - w) // 2, int(max(0, min(im.height - h, im.height * fy - h / 2))); return im.crop((x, y, x + w, y + h))


def find(ep, O, what):
    from . import scout; ep, O = Path(ep), Path(O); O.mkdir(parents=True, exist_ok=True); meta, S, _, Q = wants(ep); Q = [q for q in Q if not q["swap"].isdigit()]
    if what == "sounds":
        from . import soundbank as B; f = ep / "sounds.json"; H = json.loads(f.read_text()) if f.exists() else {"foley": {}, "pool": {}}; X = [x for x in dict.fromkeys([m["a"][0] for s in S for l in s["lines"] for m in l["marks"] if m["k"] == "x"] + ["distant explosion"]) if x not in H["foley"]]; need = {k: v for k, v in B.POOL.items() if k not in H["pool"]}
        if not X and not need: print("every sound is there"); (O / "sounds.json").write_text("{}"); return
        L = B.bank(O); print(len(L), "sounds"); A = B.find(L, X, 4) if X else {}; P = B.find(L, list(need.values()), 7, 14) if need else {}; (O / "sounds.json").write_text(json.dumps({"foley": A, "pool": {k: P[v] for k, v in need.items()}})); return
    if not Q: print("every picture is chosen already"); (O / f"{what}.json").write_text("{}"); return
    if what == "stock": q = [z for z in Q if not z.get("only")]; save(scout.footage(S, 7, Q=q)[1] if q else {}, O, what)
    elif what == "old": from . import archive; save(archive.hunt([z for z in Q if not z.get("only")], 40), O, what)
    elif what == "real": save(real(ep, meta, Q), O, what)


# ---------- deciding
_f = None


def faces(path):
    """Faces in a small picture: [(centre x, centre y, height)] as shares of the picture. YuNet, a small free face finder."""
    global _f; import cv2, urllib.request; from .config import CACHE
    im = cv2.imread(str(path))
    if im is None: return []
    if _f is None:
        p = CACHE / "yunet.onnx"
        if not p.exists(): urllib.request.urlretrieve("https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx", p)
        _f = cv2.FaceDetectorYN.create(str(p), "", (640, 360), .72)
    h, w = im.shape[:2]; im = cv2.resize(im, (640, round(640 * h / w))); _f.setInputSize((im.shape[1], im.shape[0])); _, L = _f.detect(im); return [((b[0] + b[2] / 2) / im.shape[1], (b[1] + b[3] / 2) / im.shape[0], b[3] / im.shape[0]) for b in (L if L is not None else [])]


def board(rows, path, n=6):
    """Rows of candidates under the words they belong to, numbered."""
    from PIL import Image, ImageDraw, ImageFont; f = ImageFont.truetype("DejaVuSans-Bold.ttf", 15); w, h = 300, 169; I = Image.new("RGB", (w * n, (h + 46) * len(rows)), "#111"); d = ImageDraw.Draw(I)
    for r, (q, L) in enumerate(rows):
        y = r * (h + 46); d.text((4, y + 3), f"ROW {r + 1}  [{q['key']}]  SAID: {q['say'][:110]}", fill="#fff", font=f); d.text((4, y + 23), f"WANTED: {(q.get('name') + ', ' if q.get('name') else '') + ' or '.join(q['a'])}"[:150], fill="#fb0", font=f)
        for i, c in enumerate(L[:n]):
            if Path(c["file"] or "-").is_file(): I.paste(Image.open(c["file"]).resize((w - 4, h)), (i * w, y + 44))
            d.rectangle((i * w, y + 44, i * w + 24, y + 64), fill="#000"); d.text((i * w + 6, y + 45), str(i + 1), fill="#0f0", font=f)
    I.save(path, quality=82); return path


JUDGE = """You choose pictures for a documentary about: {topic}. Each row of the sheet belongs to one sentence. SAID is what the narrator says while the picture is on screen. WANTED is what the picture should show. The numbered pictures are the choices.
For every row decide which pictures really SHOW what is wanted or what is said, so that a viewer sees the same thing he hears. Be strict: a wrong object, a wrong place, a wrong century, a cartoon, a presenter, a logo, big text, or a happy advertising mood does not fit.
Never choose, even when nothing else is there: swastikas, Nazi or other hate symbols; a green screen; social media signs; a virus or a pandemic face mask; a smartphone, a laptop or a flat screen when the story happens before 2007; the clear face of an actor when SAID speaks of one real person.
Captions of the real pictures, by row and number:
{caps}
Answer in JSON: {{"rows": [{{"row": 1, "fits": [best number first, then others that also fit], "sure": 0 to 10, "sees": "what the best one shows, in five words"}}]}}. "fits" is an empty list when no picture fits. One entry for each row, {n} in all."""


def judge(topic, todo, O):
    """A second pair of eyes (free Gemini, the light model). Returns {key: (fitting numbers, how sure, what it sees)}; empty when there is no key or the day is used up."""
    out = {}
    if not os.getenv("GEMINI_API_KEY"): print("no Gemini key: the choice rests on the picture model alone"); return out
    from . import gemini
    for i in range(0, len(todo), 6):
        rows = todo[i:i + 6]; p = board(rows, O / f"choice-{i // 6 + 1:03}.jpg"); caps = "\n".join(f"row {r + 1}, {j + 1}: {c['title']}. {c.get('about', '')}"[:260] for r, (q, L) in enumerate(rows) for j, c in enumerate(L[:6]) if c["id"][:2] in ("ph", "fm")) or "none"
        try: A = gemini.ask(JUDGE.format(topic=topic, caps=caps, n=len(rows)), [p.read_bytes()], kind="look", temperature=0)
        except SystemExit as e: print("second look stopped:", str(e)[:160]); break
        except Exception as e: print("second look failed for one sheet:", str(e)[:120]); continue
        for a in (A.get("rows", []) if isinstance(A, dict) else A if isinstance(A, list) else []):
            try: q, L = rows[int(a["row"]) - 1]; out[q["key"]] = ([int(z) for z in a.get("fits", []) if 0 < int(z) <= len(L)], float(a.get("sure", 5)), str(a.get("sees", ""))[:60])
            except (KeyError, ValueError, TypeError, IndexError): pass
        print("second look", min(i + 6, len(todo)), "/", len(todo), flush=True); time.sleep(4)
    return out


def steady(c, need):
    """Is this clip bright enough and free of scene changes for as long as it is needed? Moves the start if that helps. False: do not use it."""
    import numpy as np; from . import scout
    if c["id"].startswith(("ia:", "fm:")): return c["len"] >= min(need, 2.4)
    p = scout.T / (re.sub(r"\W", "_", c["id"]) + ".mp4")
    if not p.exists():
        r = scout.get(c["small"])
        if r is None or not r.ok: return False
        p.write_bytes(r.content)
    g = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-vf", "fps=5,scale=48:27,format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout, np.uint8); g = g[:len(g) // 1296 * 1296].reshape(-1, 1296).astype(int)
    if len(g) < 7: return False
    cut = [0.0] + [(k + 1) / 5 for k in np.where(np.abs(np.diff(g, axis=0)).mean(1) > 24)[0]] + [len(g) / 5]; a, b = next(((a, b) for a, b in zip(cut, cut[1:]) if a <= c["t"] < b), (0, len(g) / 5)); lead = min(1.2, need * .3)
    if b - a < min(need * .55 + .3, 2.2) or g[int(a * 5):int(b * 5) + 1].mean() / 255 < .075: return False
    c["t"] = round(min(max(c["t"], a + lead + .1), max(a + lead + .1, b - need + lead - .1)), 2); return True


def choose(ep, F, O):
    from . import nasa; ep, F, O = Path(ep), Path(F), Path(O); O.mkdir(parents=True, exist_ok=True); meta, S, ALL, Q = wants(ep); rd = lambda p: json.loads(p.read_text()) if p.exists() else {}; P = rd(ep / "picks.json"); M = rd(ep / "media.json"); P.setdefault("shots", {}); P.setdefault("auto", {}); flags = [f for f in P.get("flags", []) if f["key"] not in {q["key"] for q in Q}]
    live = {q["key"] for q in ALL}; [P["auto"].pop(k) for k in list(P["auto"]) if k not in live]; [P["shots"].pop(k, None) for k in [q["key"] for q in Q]]
    C = {}
    for w in ("real", "old", "stock"):
        d = next(iter(F.glob(f"**/{w}.json")), None)
        for k, L in (rd(d) if d else {}).items(): C.setdefault(k, []).extend(dict(c, file=str(d.parent / "im" / c["im"]), w=w) for c in L)
    if any(not q["swap"].isdigit() for q in Q) and not next(iter(F.glob("**/stock.json")), None): raise SystemExit("STOPPED: the search for stock clips did not come back, so nothing was decided. Start the film again.")
    since = int(os.getenv("SINCE") or meta.get("since") or 0)  # "since: 2000" at the top of film.txt: a story of today never shows old films
    late = lambda c: not since or c["w"] == "stock" or (c["w"] == "real" and (c["id"].startswith("ph:") or all(int(y) >= since for y in re.findall(r"(?:19|20)\d\d", c.get("key", "") + " " + c.get("credit", ""))))); more = {}
    before = rd(F / "before.json")  # the choice sheet of the last run, for "open.2.1: 3" in swap.txt
    used = {}; last = {}; tag = lambda c: f"{c['id']}@{int(c['t'] // 4)}" if c["id"][:2] in ("ia", "fm") else c["id"]
    for i, q in enumerate(ALL):  # pictures that are fixed already count too
        k = q["key"]; c = P["auto"].get(k); g = [c["tag"]] if c and c.get("tag") else [f"ph:{q['a'][0]}"] if q["k"] == "p" and q["a"] else [f"fm:{q['a'][0].split('@')[0]}@{int(float(q['a'][0].split('@')[1]) // 4)}"] if q["k"] == "f" else [tag(z) for z in P["shots"].get(k, [])[:1]]
        if k not in {z["key"] for z in Q}:
            for t in g: used[t] = used.get(t, 0) + 1; last[t] = i
    todo = []; seen = {}; look = {}
    def same(c):
        """A tiny picture of the picture: the same photo often comes from two archives under two names."""
        if c["file"] not in look:
            try:
                from PIL import Image; z = list(Image.open(c["file"]).convert("L").resize((9, 8)).getdata()); look[c["file"]] = "".join("1" if z[r * 9 + k] > z[r * 9 + k + 1] else "0" for r in range(8) for k in range(8))
            except Exception: look[c["file"]] = ""
        return look[c["file"]]
    near2 = lambda a, b: bool(a and b) and sum(x != y for x, y in zip(a, b)) <= 7
    def fc(c):
        if c["file"] not in seen: seen[c["file"]] = faces(c["file"]) if Path(c["file"]).exists() else []
        return seen[c["file"]]
    for q in Q:
        L = []
        for c in C.get(q["key"], []):
            if c.get("lum", .3) < .085 or not late(c): continue
            big = [z for z in fc(c) if z[2] > .15]; cap = c.get("title", "") + " " + c.get("about", ""); c["face"] = bool(big); named = [n for n in q["names"] if shows(n, cap)] if c["w"] == "real" else []
            if q["name"] and c["w"] == "real" and big and q["name"] not in named: continue
            if big and c["w"] != "real" and (q["names"] or q["near"]): continue  # never a stock face beside a real name
            if big and c["w"] == "real" and q["names"] and not named: continue
            c["rank"] = c["score"] + (.05 if c["w"] == "real" and q["k"] == "r" else 0) + (.02 if c["w"] == "real" and q["k"] != "r" else 0) - (.02 if c["w"] == "old" and q["k"] == "s" else 0) + (.03 if c["w"] == "old" and q["k"] == "old" else 0) - (.04 if len([n for n in people(meta, S) if shows(n, cap)]) > 2 and q["name"] else 0); L.append(c)
        L.sort(key=lambda c: -c["rank"]); top, one = [], set()
        for c in L:
            if tag(c) in one or (c["w"] == "real" and any(near2(same(c), same(z)) for z in top if z["w"] == "real")): continue
            one.add(tag(c)); top.append(c)
        w = [c for c in top if c["w"] == "real"][:4 if q["k"] == "r" else 2]; rest = [c for c in top if c not in w]; k = 6 - min(len(w), 6); st = [c for c in rest if c["w"] == "stock"][:k if since else max(2, k - 2)]; od = [c for c in rest if c["w"] == "old"][:k - len(st)]; L = (w + st + od)[:6] if q["k"] != "old" else (w + od + st)[:6]; L.sort(key=lambda c: -c["rank"]); todo.append((q, L)); more[q["key"]] = top
    say = judge(meta.get("topic") or meta.get("title", ""), [z for z in todo if z[1] and not z[0]["swap"].isdigit()], O); sheets = {}; left = []; gone = 0; done = 0; shown = []
    def flag(q, why, how=2): flags.append(dict(key=q["key"], say=q["say"][:90], why=why, how=how))
    for q, L in todo:
        num = q["swap"].isdigit(); L = [dict(c, file="", w=c.get("w", "stock")) for c in before.get(q["key"], [])] if num else L; fits, sure, sees = say.get(q["key"], (None, 0, "")); need = q["sec"] + .6
        if num: order = [int(q["swap"]) - 1] if 0 < int(q["swap"]) <= len(L) else []
        elif fits is None: order = [i for i, c in enumerate(L) if c["score"] - (.3 if q["name"] and shows(q["name"], c.get("title", "") + " " + c.get("about", "")) else 0) > (.245 if c["w"] != "real" else .23)]
        else: order = sorted((f - 1 for f in fits), key=lambda i: q["k"] == "r" and L[i]["w"] != "real")  # a real picture that fits always comes before a stock clip
        for z, i in enumerate(order if not num and fits is not None else []): L[i]["fit"] = z  # the order the second look liked them in
        got = []; unfit = 0
        if not num: twin = lambda c: next((z["_t"] for z in shown if c["w"] == "real" and near2(same(c), z["_s"])), tag(c))
        for i in order:
            c = L[i]; t = tag(c) if num else twin(c); c["_tag"] = t
            if not num and (used.get(t, 0) >= 2 or q["n"] - last.get(t, -999) < 25): continue
            if c["id"][:2] != "ph" and not steady(c, need) and not num: unfit += 1; continue
            if c["id"].startswith("ph:") and not c["url"]:
                c["url"] = nasa.asset(c["nasa"], ("~large.jpg", "~orig.jpg", "~medium.jpg")) or ""
                if not c["url"]: continue
            got.append(c); shown.append(dict(_t=t, _s=same(c) if c["w"] == "real" and c["file"] else ""))
            if len(got) >= (2 if q["sec"] > 4.2 and c["w"] != "real" else 1): break
        first = q["key"] == ALL[0]["key"]
        if not got and not num and (first or gone >= 2):  # the film may not start in the dark, and one picture may not stay for ever
            for c in sorted(L, key=lambda c: -c["rank"]):
                if c.get("face") and (q["names"] or q["near"]) or used.get(tag(c), 0) >= 2 or (c["id"].startswith("ph:") and not c["url"]) or (c["id"][:2] != "ph" and not steady(c, need)): continue
                got = [c]; flag(q, f"No picture really showed \"{q['a'][0]}\". The nearest one was used.", 3); break
        if not got and num: P["auto"][q["key"]] = dict(h=q["h"], k="gone", a=[]); gone += 1; continue  # "KEY: 0" in swap.txt: the picture before it stays
        if not got:
            P["auto"][q["key"]] = dict(h=q["h"], k="gone", a=[]); gone += 1; flag(q, (f"The clips for \"{q['a'][0]}\" were too short or too dark" if unfit else f"No picture fitted \"{q['name'] or q['a'][0]}\"") + ", so the one before it stays on screen." + (" Nobody's caption proved the person." if q["name"] else ""), 2 if gone < 3 else 3); L = L + [c for c in more.get(q["key"], []) if c not in L][:12 - len(L)]; sheets[q["key"]] = L; left.append((q, L)); continue
        gone = 0; c = got[0]; done += 1; face = fc(c) if c["file"] else []; big = max(face, key=lambda z: z[2], default=None)
        for z in got: t = z.get("_tag") or tag(z); used[t] = used.get(t, 0) + 1; last[t] = q["n"]
        if c["id"].startswith("ph:"):
            M.setdefault(c["key"], {k: c[k] for k in ("url", "credit", "title", "page", "licence", "maker") if c.get(k)}); mv = ("in", "left", "arc", "right", "up", "in", "right", "arc")[done % 8]; P["auto"][q["key"]] = dict(h=q["h"], k="p", a=[c["key"], "in" if big else mv, f"{big[0]:.2f} {max(.2, min(.7, .25 + .34 * big[1])):.2f}" if big else ".5 .45"], tag=tag(c))
        elif c["id"].startswith("fm:"): M.setdefault(c["key"], {k: c[k] for k in ("url", "credit", "title", "page", "licence", "maker") if c.get(k)}); P["auto"][q["key"]] = dict(h=q["h"], k="f", a=[f"{c['key']}@{c['t'] + .2:g}", ".5"], tag=tag(c))
        else: P["auto"][q["key"]] = dict(h=q["h"], k="old" if q["k"] == "old" else "s", a=q["a"], tag=tag(c)); P["shots"][q["key"]] = [{**{k: z[k] for k in ("id", "title", "page", "small", "url", "maker", "license", "score", "t") if k in z}, "dur": z.get("dur") or z.get("len"), "ok": True} for z in got]
        if not num and fits is not None and sure < 5: flag(q, f"Not sure that this picture fits \"{q['a'][0]}\" (it shows: {sees}).")
        if not num and fits is None: flag(q, "Chosen without the second look.", 1)
        if q["name"] and c["w"] == "real" and big and len([z for z in face if z[2] > .12]) > 1: flag(q, f"Is {q['name']} easy to recognise here? There are several people in the picture. Its caption: {(c.get('about') or c['title'])[:140]}", 1)
        if q["name"] and not shows(q["name"], c.get("title", "") + " " + c.get("about", "")): flag(q, f"There was no photo proven to be {q['name']}. A neutral picture is there instead.", 2)
        sheets[q["key"]] = L
    for i in range(0, len(left), 8): board(left[i:i + 8], O / f"left-{i // 8 + 1:02}.jpg", 8)  # what still has no picture, with more to choose from: write "KEY: NUMBER" in swap.txt
    H = rd(ep / "sounds.json") or {"foley": {}, "pool": {}}; d = next(iter(F.glob("**/sounds.json")), None); N = rd(d) if d else {}; cl = lambda z: {k: z[k] for k in ("id", "title", "url", "maker", "license")}; quiet = []
    if not N and not H["pool"]:  # the sound search did not come back: the sounds of earlier films are better than silence
        for f in sorted(ep.parent.glob("*/sounds.json")):
            z = rd(f); H["pool"].update(z.get("pool", {})); H["foley"].update({k: v for k, v in z.get("foley", {}).items() if k in {m["a"][0] for s in S for l in s["lines"] for m in l["marks"] if m["k"] == "x"}})
        flags.append(dict(key="sound", say="", why="The sound search did not come back, so sounds of earlier films were used.", how=1))
    for k, L in N.get("foley", {}).items():
        ask = set(re.findall(r"[a-z]{3,}", k.lower())); own = lambda z: len(ask & set(re.findall(r"[a-z]{3,}", z["title"].lower()))) > 0; loud = lambda z: bool(re.search(r"explo|gun|scream|blast|spell|laser|game", z["title"].lower()) and not re.search(r"explo|gun|scream|blast", k.lower())); L = sorted(L, key=lambda z: -(z["score"] + .1 * own(z) - .25 * loud(z)))
        if L and L[0]["score"] >= (.3 if own(L[0]) else .45) and not loud(L[0]): H["foley"][k] = cl(L[0])
        else: quiet.append(k)
    for k, L in N.get("pool", {}).items(): H["pool"][k] = [cl(z) for z in L if z["score"] >= .2][:7] or [cl(z) for z in L[:2]]
    flags += [dict(key="sound", say="", why="No free sound was close enough to: " + ", ".join(quiet) + ". These moments have no effect of their own.", how=1)] if quiet else []
    P["flags"] = flags; dump = lambda f, o: f.write_text(json.dumps(o, indent=0, ensure_ascii=False) + "\n"); dump(ep / "picks.json", P); dump(ep / "media.json", M); dump(ep / "sounds.json", H); keep = rd(F / "before.json"); keep.update({k: [{a: b for a, b in c.items() if a not in ("file", "about", "im", "rank", "face", "_tag")} for c in L] for k, L in sheets.items() if L}); (O / "choices.json").write_text(json.dumps(keep)); extras(ep, meta, S, M, P)
    k = [P["auto"][q["key"]]["k"] for q in Q]; from collections import Counter; print("CHOSEN:", dict(Counter({"p": "real photo", "f": "real film", "s": "stock", "old": "old film", "gone": "left out"}[z] for z in k)), "| second look on", len(say), "of", len(todo))


def extras(ep, meta, S, M, P):
    """Music list, description and thumbnails, when nobody wrote them by hand."""
    f = ep / "music.json"; used = {s["music"] for s in S if s.get("music")}
    if not f.exists(): f.write_text(json.dumps({k: v for k, v in json.loads(Path("content/music.json").read_text()).items() if k in used}, indent=0))
    f = ep / "about.json"
    if not f.exists():
        links = re.findall(r"https?://[^\s)>\]]+", (ep / "sources.md").read_text()) if (ep / "sources.md").exists() else []; f.write_text(json.dumps(dict(titles=[meta["title"]] + [z.strip() for z in meta.get("titles", "").split("|") if z.strip()], about=(meta.get("about") or meta.get("topic", "")) + "\n\nPictures marked \"Reconstruction\" are stock clips, not the real people.", chapters={s["id"]: s.get("chapter") or s.get("text") or s["id"].replace("_", " ").replace("-", " ").capitalize() for s in S if s["id"] not in ("title", "end")}, sources=list(dict.fromkeys(links))[:14], tags=[z.strip() for z in meta.get("tags", meta.get("topic", "")).split(",") if z.strip()][:15], before=["Watch the film once from start to finish.", "Upload it as Private or Unlisted first. Wait until YouTube's own check is done, and make it public only when it says there are no issues.", "Read the title and the description.", "Upload captions.srt under Subtitles, English.", "Under Altered content, answer for the narration and the stock scenes the way YouTube asks."]), indent=1, ensure_ascii=False))
    f = ep / "thumbs.json"
    if not f.exists():
        T = [z.strip() for z in meta.get("thumb", "").split("|") if z.strip()] or [" ".join(meta["title"].split()[:4])]; ph = [c["a"][0] for c in P["auto"].values() if c["k"] == "p"] + [m["a"][0] for s in S for l in s["lines"] for m in l["marks"] if m["k"] == "p"]; ph = list(dict.fromkeys(p for p in ph if p in M))[:3]
        if ph: f.write_text(json.dumps([dict(bg=dict(p=p, fx=.5, fy=.4, z=1.0), words=[dict(t=w, x=36, y=600 - 150 * (len(q) - i), sz=130, **({"box": "red"} if i == len(q) - 1 else {})) for i, w in enumerate(q)]) for n, p in enumerate(ph) for q in [[z.strip() for z in T[n % len(T)].split("/")]]], indent=0))


# ---------- the last look
CHECK = """These are pictures from a finished documentary about: {topic}. Under each picture stands its name, its second in the film and the words spoken over it.
Name ONLY pictures a strict viewer would complain about: the picture shows something clearly different from the words; it is almost black; it is broken or empty; a foreign logo or watermark is visible; or a stock actor looks as if he were the real person who is named. Do not complain about small things: a group photo, a person seen from behind or without a visible face, a detail that is told but cannot be seen, or a plain, neutral picture that fits the mood are all fine. Black pictures with one short sentence of text on them are wanted.
Answer in JSON: {{"wrong": [{{"key": "name of the picture", "why": "one short sentence", "how": 1 to 3 (3 is worst)}}]}}. Use an empty list when all are fine."""


def check(ep, O):
    import cv2, numpy as np; from PIL import Image, ImageDraw, ImageFont; from .config import ROOT, CACHE; ep, O = Path(ep), Path(O); wk = ROOT / "work" / ep.name; P = json.loads((wk / "plan.json").read_text()); K = json.loads((ep / "picks.json").read_text()) if (ep / "picks.json").exists() else {}; meta = P["meta"]; film = wk / "film.mp4"; c = cv2.VideoCapture(str(film)); by = {}; flags = []; SH = P["shots"]; mm = lambda s: f"{int(s // 60)}:{int(s % 60):02}"; ims = []
    for q in SH: by.setdefault(q["key"], q)
    for q in SH:
        c.set(0, 1000 * (q["start"] + (q["end"] - q["start"]) * .6)); ok, im = c.read(); ims.append(cv2.resize(im, (480, 270))[..., ::-1] if ok else np.zeros((270, 480, 3), np.uint8))
        if ok and im[60:-60].mean() < 9 and q["k"] not in ("black", "title", "end", "d", "map"): flags.append(dict(key=q["key"], why="This picture is almost black.", how=3))
        if q["end"] - q["start"] > 9 and q["k"] not in ("title", "end", "d", "f", "black"): flags.append(dict(key=q["key"], why=f"One picture stays for {q['end'] - q['start']:.0f} seconds.", how=2))
    say = lambda q: " ".join(z["w"] for z in P["words"] if q["start"] - .05 <= z["t"] < q["end"] - .05); F = ImageFont.truetype("DejaVuSans.ttf", 13)
    def tile(L, path, cols=4):
        I = Image.new("RGB", (484 * cols, 312 * -(-len(L) // cols)), "#fff"); d = ImageDraw.Draw(I)
        for n, i in enumerate(L): x, y = n % cols * 484, n // cols * 312; I.paste(Image.fromarray(ims[i]), (x, y)); d.text((x + 3, y + 273), f"{SH[i]['key']}   {mm(SH[i]['start'])}", fill="#a30", font=F); d.text((x + 3, y + 291), say(SH[i])[:66], fill="#000", font=F)
        I.save(path, quality=82); return path
    from . import recheck; X = {k for k, v in story.swaps(ep).items() if v.isdigit()}; known, told = recheck.known(ep, P) if "recheck" in K else (set(), {}); look = 0; EYE = [i for i, q in enumerate(SH) if q["key"] not in known and q["key"] not in X and q["k"] in ("p", "f", "s", "old", "cards")]  # what the recheck found good, or a person chose, is not looked at again
    if os.getenv("GEMINI_API_KEY"):
        from . import gemini
        for a in range(0, len(EYE), 12):
            try: A = gemini.ask(CHECK.format(topic=meta.get("topic") or meta.get("title", "")), [tile(EYE[a:a + 12], wk / "look.jpg").read_bytes()], kind="look", temperature=0); look += 1
            except (SystemExit, Exception) as e: print("last look stopped:", str(e)[:120]); break
            for w in (A.get("wrong", []) if isinstance(A, dict) else []):
                if isinstance(w, dict) and w.get("key") in by: flags.append(dict(key=w["key"], why=str(w.get("why", ""))[:160], how=min(3, max(1, int(w.get("how", 2) or 2)))))
            time.sleep(4)
    flags += [dict(key=k, why=v["why"], how=v["how"]) for k, v in K.get("doubts", {}).items() if v["how"] > 1]
    old = [dict(f) for f in K.get("flags", []) if f["how"] >= 2 or f["key"] == "sound" or "easy to recognise" in f["why"]]; vf = ep / "voice" / "check.json"; V = json.loads(vf.read_text()) if vf.exists() else {}; tk = json.loads((ep / "voice" / "takes.json").read_text()); at = {s["id"]: s["start"] for s in P["scenes"]}; voice = []
    for t in tk:
        v = V.get(t["file"], {})
        if v and not v["ok"]: voice.append(f"**Voice, from {mm(at[t['scenes'][0]])}:** " + "; ".join((v["jumps"] + v["where"])[:3] or [f"{100 * v['wrong']:.0f}% of the words were not understood"]))
    if not V and meta.get("voice", "").lower() != "free": voice.append("**Voice:** the recordings were not compared with the script.")
    G = {}
    for f in flags + old: g = G.setdefault(f["key"], dict(key=f["key"], why=[], how=0)); g["why"] += [f["why"]] if f["why"] not in g["why"] else []; g["how"] = max(g["how"], f["how"])
    snd = G.pop("sound", None); RAW = story.shots(story.read(ep / "film.txt", raw=True)[1]); ORD = [q["key"] for q in RAW]; own = {q["key"]: q["say"] for q in RAW}; near = lambda k: by.get(k) or next((by[z] for z in reversed(ORD[:ORD.index(k)] if k in ORD else []) if z in by), None); L = sorted((g for g in G.values() if g["key"] not in X and told.get(g["key"]) != " ".join(g["why"])), key=lambda g: -g["how"]); L = recheck.second(ep, P, [g for g in L if near(g["key"])], near, film) if "recheck" in K else [g for g in L if near(g["key"])]; top = L[:12]; top.sort(key=lambda g: near(g["key"])["start"]); cf = O / "choices.json"; C = json.loads(cf.read_text()) if cf.exists() else {}
    if top: recheck.sheet([(g, near(g["key"]), ims[SH.index(near(g["key"]))], own.get(g["key"]) or say(near(g["key"]))) for g in top], C, json.loads((ep / "media.json").read_text()), O / "spots.jpg", mm)
    if "recheck" in K: K["told"] = {**told, **{g["key"]: " ".join(g["why"]) for g in top}}; (ep / "picks.json").write_text(json.dumps(K, indent=0, ensure_ascii=False) + "\n")
    real = sum(q["k"] in ("p", "f", "cards") for q in SH); stock = sum(q["k"] in ("s", "old") for q in SH); snds = json.loads((wk / "sounds.json").read_text()) if (wk / "sounds.json").exists() else []; test = meta.get("voice", "").lower() == "free"
    R = [f"# {meta.get('title', ep.name)}", "", ("**TEST with the free voice. Not for publishing.**\n" if test else "") + f"{mm(P['dur'])} long, {len(SH)} pictures: {real} real, {stock} stock or old film. {len(snds)} sounds.", ""]
    R += ["## The short check", "", "Open spots.jpg. Each row is one doubtful place: the picture that is in the film now, and the other choices with their numbers. Answer only with lines like these, and only for rows that need a change:", "", "- `KEY: 3` takes picture 3", "- `KEY: 0` leaves it out, the picture before it stays", "- `KEY: old wooden door` searches for something else", "", f"The lines go into `content/episodes/{ep.name}/swap.txt`. Saving that file builds the film again. Nothing else has to be read or looked at.", ""] + ([f"{n + 1}. **{mm(near(g['key'])['start'])}** (`{g['key']}`): {' '.join(g['why'])}" for n, g in enumerate(top)] or ["Nothing stood out."]) + ([f"\n{len(L) - len(top)} smaller doubts are in picks.json under \"flags\"."] if len(L) > len(top) else []) + ([""] + ["- " + v for v in voice] if voice else []) + (["", "- **Sound:** " + " ".join(snd["why"])] if snd else [])
    R += recheck.told(K) + ([""] + ["The last look at the finished film did not run: today's free limit was used up."] if EYE and not look and os.getenv("GEMINI_API_KEY") else [])
    (O / "report.md").write_text("\n".join(R) + "\n"); print("\n".join(R))


if __name__ == "__main__":
    c = sys.argv[1]; a = sys.argv[2:]; {"gate": gate, "find": find, "choose": choose, "check": check}[c](*a)
