# The Columbia board's own report and photo archive (US government, public domain): text to check facts, pictures for the film.
set -e
pip install -q requests pillow; sudo apt-get install -y -qq poppler-utils ffmpeg fonts-dejavu-core >/dev/null 2>&1
UA="Mozilla/5.0 (X11; Linux x86_64) Chrome/131"
curl -sSL -A "$UA" -o /tmp/v1.pdf https://www.nasa.gov/wp-content/uploads/static/history/columbia/reports/CAIBreportv1.pdf; curl -sSL -A "$UA" -o /tmp/rocha.pdf https://ntrs.nasa.gov/api/citations/20150009327/downloads/20150009327.pdf || true
pdftotext -layout /tmp/rocha.pdf out/rocha.txt || true; pdftotext /tmp/v1.pdf out/report.txt; pdfinfo /tmp/v1.pdf | grep Pages
python -u - <<'P'
import re, io, time, json, subprocess, requests; from urllib.parse import urljoin; from PIL import Image, ImageDraw, ImageFont; from pathlib import Path
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (X11; Linux x86_64) Chrome/131"; B = "https://govinfo.library.unt.edu/caib/photos/default.html"; F = ImageFont.truetype("DejaVuSans.ttf", 11); seen, todo, P = set(), [B], {}
while todo and len(seen) < 260:
    u = todo.pop(0)
    if u in seen: continue
    seen.add(u); time.sleep(.4)
    try: r = S.get(u, timeout=25)
    except Exception: continue
    if not r.ok: continue
    for h in re.findall(r'href="([^"]+)"', r.text):
        v = urljoin(u, h.replace("&amp;", "&"))
        if "/caib/photos/" in v and ".htm" in v and v not in seen and "thumbnails=yes" not in v and re.search(r"/view|materials_testing|shuttle_debris|caib_activities", v): (todo.insert(0, v) if "/view" in v else todo.append(v))
    m = re.search(r"/view.*photo_id=(\d+)", u)
    if m:
        im = [urljoin(u, x) for x in re.findall(r'src="([^"]+\.(?:jpe?g|JPE?G))"', r.text) if "/photos/" in x and "icon" not in x and "navigation" not in x]; big = [urljoin(u, x) for x in re.findall(r'href="([^"]+\.(?:jpe?g|JPE?G))"', r.text)]; t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", r.text)); i = t.find("CAIB Photo"); P["caib" + m[1]] = dict(url=(big or im or [""])[0], show=(im or big or [""])[0], about=t[i:i + 320] if i >= 0 else t[-300:])
print(len(seen), "pages", len(P), "photos"); L = [(k, v) for k, v in sorted(P.items(), key=lambda z: int(z[0][4:])) if v["url"]]
for s in range(0, len(L), 48):
    I = Image.new("RGB", (8 * 236, 6 * 190), "#111"); d = ImageDraw.Draw(I)
    for j, (k, v) in enumerate(L[s:s + 48]):
        try: im = Image.open(io.BytesIO(S.get(v["show"], timeout=30).content)).convert("RGB"); v["size"] = im.size; im.thumbnail((230, 170)); I.paste(im, (j % 8 * 236, j // 8 * 190)); d.text((j % 8 * 236 + 2, j // 8 * 190 + 172), k, fill="#fd0", font=F); time.sleep(.2)
        except Exception as e: print(k, e)
    I.save(f"out/caib-{s // 48 + 1}.jpg", quality=80)
json.dump(dict(L), open("out/caib.json", "w"), indent=0)
P
# every picture inside chapters 2, 3 and 6 with its page
mkdir -p /tmp/fig; for r in "28 48" "50 86" "122 178"; do set -- $r; pdfimages -f $1 -l $2 -png -p /tmp/v1.pdf /tmp/fig/f$1 || true; done
python -u - <<'P'
from PIL import Image, ImageDraw, ImageFont; from pathlib import Path; F = ImageFont.truetype("DejaVuSans.ttf", 11); L = []
for f in sorted(Path("/tmp/fig").glob("*.png")):
    try: im = Image.open(f); im.load()
    except Exception: continue
    if im.width >= 500 and im.height >= 300: L.append((f, im.size))
print(len(L), "figures"); Path("out/fig").mkdir(exist_ok=True)
for s in range(0, len(L), 48):
    I = Image.new("RGB", (8 * 236, 6 * 190), "#333"); d = ImageDraw.Draw(I)
    for j, (f, z) in enumerate(L[s:s + 48]): im = Image.open(f).convert("RGB"); im.save(f"out/fig/{f.stem}.jpg", quality=88); im.thumbnail((230, 170)); I.paste(im, (j % 8 * 236, j // 8 * 190)); d.text((j % 8 * 236 + 2, j // 8 * 190 + 172), f"{f.stem} {z[0]}x{z[1]}", fill="#fd0", font=F)
    I.save(f"out/figures-{s // 48 + 1}.jpg", quality=80)
P
du -sh out; echo done
