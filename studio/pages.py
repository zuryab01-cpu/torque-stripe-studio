"""Pictures from official reports (PDF). python -m studio.pages EPISODE_DIR OUT_DIR reads pages.txt in the film's folder:
sheet | URL | 1-172                         all these pages, small, on sheets
page | URL | 34, 57-60                      these pages, big enough to read
image | URL | 34, 57-60                     the photos inside these pages, as they are in the file
crop | KEY | URL | PAGE | X0 Y0 X1 Y1 | credit | what it shows      a part of a page (0 to 1), kept as real/KEY.jpg and written into media.json
crop | KEY | URL | PAGE | image 2 | credit | what it shows          the second photo inside that page
  ("turn" after the numbers turns a sideways picture upright and softens an old photocopy; "pad" puts a drawing on a white 16:9 sheet, so that nothing is cut off)
still | KEY | URL | SECOND | X0 Y0 X1 Y1 | credit | what it shows   one picture out of a free film, for cards and thumbnails
see | KEY | 890-905, 1172-1190/2     the exact seconds of a film from media.json on a sheet (every second, or every 2), to find a start for [f: KEY@SECOND]
keep | KEY | URL [URL2]     a free photo that media.json already has: this copy of it is saved in real/ (for sites that refuse too many downloads)
film | KEY | URL | credit | title | licence     a free film for [f: KEY@SECOND], written into media.json
Pages are counted from 1, as a PDF reader counts them."""
import io, json, re, subprocess, sys, time
from pathlib import Path
import fitz, requests
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126 Safari/537.36"}; D = {}


def patient(L):
    """The first of these addresses that answers. When a site says "too many requests", wait as long as it asks (twice), then try the next one."""
    for u in L:
        for i in range(3):
            q = requests.get(u, timeout=120, headers={"User-Agent": "torque-stripe-studio/1.0 (documentary research)"})
            if q.ok: time.sleep(3); return q.content
            w = q.headers.get("retry-after") or ""; print("wait", q.status_code, w, u[-60:], flush=True); time.sleep(min(300, int(w) if w.isdigit() else 30) + 3)
    raise SystemExit(f"no copy of {L[0]}")


def doc(u):
    if u not in D: r = requests.get(u, headers=UA, timeout=300); r.raise_for_status(); D[u] = fitz.open(stream=r.content, filetype="pdf"); print(u, len(D[u]), "pages", flush=True)
    return D[u]


def nums(s): return [n for q in s.split(",") for a, _, b in [q.strip().partition("-")] for n in range(int(a), int(b or a) + 1)]


def draw(p, dpi, clip=None): x = p.get_pixmap(dpi=dpi, clip=clip, alpha=False); return Image.frombytes("RGB", (x.width, x.height), x.samples)


def photos(d, p):
    out = []
    for q in p.get_images():
        try: x = fitz.Pixmap(d, q[0]); x = fitz.Pixmap(fitz.csRGB, x) if x.n - x.alpha != 3 else x; x = fitz.Pixmap(x, 0) if x.alpha else x
        except Exception as e: print("photo", str(e)[:60]); continue
        if x.width > 250 and x.height > 150: out.append(Image.frombytes("RGB", (x.width, x.height), x.samples))
    return out


if __name__ == "__main__":
    E, O = Path(sys.argv[1]), Path(sys.argv[2]); O.mkdir(exist_ok=True); F = ImageFont.load_default(18); f = E / "media.json"; M = json.loads(f.read_text()) if f.exists() else {}; n = 0; new = 0
    for ln in (E / "pages.txt").read_text().splitlines():
        a = [q.strip() for q in ln.split("|")]
        if len(a) < 3 or ln.startswith("#"): continue
        try:
            if a[0] == "see":
                from concurrent.futures import ThreadPoolExecutor
                T = [round(float(x) + i * float(s or 1), 2) for x, y, s in re.findall(r"([\d.]+)-([\d.]+)(?:/([\d.]+))?", a[2]) for i in range(int((float(y) - float(x)) / float(s or 1)) + 1)]; u = M[a[1]]["url"]
                def one(t):
                    g = O / f"s-{a[1]}-{t}.jpg"; subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-ss", str(t), "-i", u, "-frames:v", "1", "-vf", "scale=300:-2", str(g)], timeout=600)
                    im = Image.open(g).convert("RGB") if g.exists() else Image.new("RGB", (300, 170)); g.unlink(missing_ok=True); ImageDraw.Draw(im).rectangle([0, 0, 92, 24], fill="#000"); ImageDraw.Draw(im).text((4, 2), str(t), fill="#fd0", font=F); return im
                with ThreadPoolExecutor(4) as ex: I = list(ex.map(one, T))
                h = I[0].height
                for p in range(0, len(I), 48):
                    Z = Image.new("RGB", (8 * 304, 6 * (h + 4)), "#222"); [Z.paste(im, (i % 8 * 304, i // 8 * (h + 4))) for i, im in enumerate(I[p:p + 48])]; Z.crop((0, 0, 8 * 304, -(-len(I[p:p + 48]) // 8) * (h + 4))).save(O / f"see-{a[1]}-{p // 48 + 1}.jpg", quality=80)
                print("seen", a[1], len(I), flush=True); continue
            if a[0] == "keep":
                im = Image.open(io.BytesIO(patient(a[2].split()))).convert("RGB"); im.thumbnail((2560, 2560)); real = E / "real"; real.mkdir(exist_ok=True); im.save(real / f"{a[1]}.jpg", quality=90); q = f"{E.as_posix().lstrip('./')}/real/{a[1]}.jpg"; M[a[1]].update(local=q, url=f"https://raw.githubusercontent.com/zuryab01-cpu/torque-stripe-studio/main/{q}"); new += 1; print("kept", a[1], im.size, flush=True); continue
            if a[0] == "film": M[a[1]] = dict(url=a[2], credit=a[3], title=a[4], licence=a[5], page="/".join(a[2].split("/")[:5]).replace("/download/", "/details/")); new += 1; continue
            if a[0] == "still":
                _, key, u, sec, box, credit, title = a[:7]; b = [float(z) for z in box.split()]; t = O / "still.png"; t.unlink(missing_ok=True); subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-ss", sec, "-i", u, "-frames:v", "1", str(t)], check=True, timeout=900); im = Image.open(t).convert("RGB"); w, h = im.size; im = im.crop((int(b[0] * w), int(b[1] * h), int(b[2] * w), int(b[3] * h))); t.unlink(); pg = sec
            if a[0] in ("crop", "still"):
                if a[0] == "crop": _, key, u, pg, box, credit, title = a[:7]; d = doc(u); p = d[int(pg) - 1]
                if a[0] == "still": pass
                elif box.startswith("image"): im = photos(d, p)[int(box.split()[1]) - 1]
                else: r = p.rect; b = [float(z) for z in box.split()[:4]]; c = fitz.Rect(r.x0 + b[0] * r.width, r.y0 + b[1] * r.height, r.x0 + b[2] * r.width, r.y0 + b[3] * r.height); im = draw(p, min(400, int(2200 / (c.width / 72))), c)
                if box.endswith("turn"): im = im.transpose(Image.ROTATE_270); im = im.filter(ImageFilter.GaussianBlur(im.width / 650))
                if box.endswith("pad"): w, h = im.size; W = max(w, round(h * 16 / 9)); H = max(h, round(W * 9 / 16)); q = Image.new("RGB", (round(W * 1.06), round(H * 1.06)), "#fff"); q.paste(im, ((q.width - w) // 2, (q.height - h) // 2)); im = q
                if im.width < 1920: k = 1920 / im.width; im = im.resize((1920, round(im.height * k)), Image.LANCZOS)
                (E / "real").mkdir(exist_ok=True); im.save(E / "real" / f"{key}.jpg", quality=86); M[key] = dict(url=f"https://raw.githubusercontent.com/zuryab01-cpu/torque-stripe-studio/main/{E.as_posix()}/real/{key}.jpg", local=f"{E.as_posix()}/real/{key}.jpg", credit=credit, title=title, page=f"{u}#page={pg}" if a[0] == "crop" else u, licence="Printed in a US government report" if a[0] == "crop" else "Film of a US government agency"); im.thumbnail((900, 900)); im.save(O / f"crop-{key}.jpg", quality=80); new += 1; print("kept", key, flush=True); continue
            n += 1; d = doc(a[1]); L = [q for q in nums(a[2]) if q <= len(d)]
            if a[0] == "page":
                for q in L: draw(d[q - 1], 95).save(O / f"doc{n}-p{q:03}.jpg", quality=72)
            elif a[0] == "image":
                for q in L:
                    for i, im in enumerate(photos(d, d[q - 1])): im.thumbnail((1000, 1000)); im.save(O / f"doc{n}-p{q:03}-image{i + 1}.jpg", quality=78)
            elif a[0] == "sheet":
                for s in range(0, len(L), 40):
                    I = Image.new("RGB", (10 * 190, 4 * 250), "#555"); w = ImageDraw.Draw(I)
                    for j, q in enumerate(L[s:s + 40]): im = draw(d[q - 1], 30); im.thumbnail((184, 244)); I.paste(im, (j % 10 * 190, j // 10 * 250)); w.rectangle((j % 10 * 190, j // 10 * 250, j % 10 * 190 + 40, j // 10 * 250 + 22), fill="#000"); w.text((j % 10 * 190 + 3, j // 10 * 250 + 1), str(q), fill="#fd0", font=F)
                    I.save(O / f"doc{n}-sheet{s // 40 + 1}.jpg", quality=72)
        except Exception as e: print("PROBLEM:", ln[:90], "->", str(e)[:200], flush=True)
    if new: f.write_text(json.dumps(M, indent=0, ensure_ascii=False) + "\n")
