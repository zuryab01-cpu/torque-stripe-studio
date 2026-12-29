"""Our own pictures of the pressure test: a gauge, a number on a screen, two pipes, and the line that crept up. One small film, no stock needed.
python -m studio.gauge OUT.mp4            the whole film
python -m studio.gauge OUT.jpg 5 33 78    single moments, to look at
Every part is ten or twelve seconds long. PARTS says what each one shows; write [f: gauge@SECOND | .5] in film.txt."""
import math, subprocess, sys
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

W, H, FPS, Z = 1920, 1080, 30, 2
F = Path("/usr/share/fonts/truetype/dejavu"); font = {}; KEEP = {}; MONO = "DejaVuSansMono-Bold.ttf"
def T(s, f="DejaVuSans-Bold.ttf"): return font.setdefault((s, f), ImageFont.truetype(str(F / f), s))
AMB, GRN, RED, DIM, INK = (255, 176, 58), (110, 220, 140), (232, 74, 56), (120, 128, 134), (228, 230, 226)
def ease(q): q = max(0.0, min(1.0, q)); return q * q * (3 - 2 * q)
def path(t, P):
    """P: [(second, value)], eased from point to point, with the small tremble of a real needle."""
    v = P[0][1]
    for (a, x), (b, y) in zip(P, P[1:]):
        if t >= a: v = x + (y - x) * ease((t - a) / max(.01, b - a))
    return max(0, v + (0 if v < 1 else 2.2 * math.sin(t * 7.1) + 1.4 * math.sin(t * 17.3)))


def ground(r=900, c=(26, 33, 38)):
    im = Image.new("RGB", (W // 8, H // 8), (5, 7, 9)); x, y, r = W // 16, H // 16, r // 8
    ImageDraw.Draw(im).ellipse((x - r, y - r, x + r, y + r), fill=c); return im.filter(ImageFilter.GaussianBlur(38)).resize((W, H), Image.BICUBIC)


def dial(R, label, top=2000):
    """The face of a gauge, drawn once."""
    S = R * 2 * Z; im = Image.new("RGBA", (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im); c = S / 2; r = R * Z
    for k in range(40): g = 30 + int(150 * (math.sin(k / 40 * math.pi * 2.2 + .7) * .5 + .5)); e = k * r * .0022; d.ellipse((c - r + e, c - r + e, c + r - e, c + r - e), fill=(g, g, g + 4, 255))
    d.ellipse((c - r * .905, c - r * .905, c + r * .905, c + r * .905), fill=(8, 10, 12, 255)); d.ellipse((c - r * .885, c - r * .885, c + r * .885, c + r * .885), fill=(20, 24, 27, 255))
    for v in range(0, top + 1, 50):
        a = math.radians(135 + 270 * v / top); big = v % 500 == 0; mid = v % 100 == 0; i = .7 if big else .75 if mid else .785; d.line((c + math.cos(a) * r * i, c + math.sin(a) * r * i, c + math.cos(a) * r * .83, c + math.sin(a) * r * .83), fill=INK if mid else DIM, width=int(r * (.018 if big else .01 if mid else .005)))
        if big: d.text((c + math.cos(a) * r * .57, c + math.sin(a) * r * .57), f"{v:,}", font=T(int(r * .088)), fill=INK, anchor="mm")
    d.text((c, c - r * .3), "PSI", font=T(int(r * .085)), fill=DIM, anchor="mm")
    if label: d.text((c, c + r * .34), label, font=T(int(r * .062)), fill=INK, anchor="mm")
    return im.resize((R * 2, R * 2), Image.LANCZOS)


def needle(im, cx, cy, R, v, top=2000):
    m = int(R * .84); L = Image.new("RGBA", (m * 2 * Z, m * 2 * Z), (0, 0, 0, 0)); d = ImageDraw.Draw(L); c = m * Z; a = math.radians(135 + 270 * v / top); r = R * Z; n = a + math.pi / 2; w = r * .02
    P = [(c + math.cos(a) * r * .76, c + math.sin(a) * r * .76), (c + math.cos(n) * w, c + math.sin(n) * w), (c - math.cos(a) * r * .17, c - math.sin(a) * r * .17), (c - math.cos(n) * w, c - math.sin(n) * w)]
    s = L.copy(); ImageDraw.Draw(s).polygon([(x + r * .015, y + r * .025) for x, y in P], fill=(0, 0, 0, 150)); s = s.resize((m * 2, m * 2)).filter(ImageFilter.GaussianBlur(5)); d.polygon(P, fill=RED + (255,)); d.ellipse((c - r * .055, c - r * .055, c + r * .055, c + r * .055), fill=(150, 154, 156, 255)); d.ellipse((c - r * .03, c - r * .03, c + r * .03, c + r * .03), fill=(60, 63, 66, 255))
    im.paste(s, (cx - m, cy - m), s); L = L.resize((m * 2, m * 2), Image.LANCZOS); im.paste(L, (cx - m, cy - m), L)


def glow(im, xy, text, f, col, anchor="mm"):
    x0, y0, x1, y1 = ImageDraw.Draw(im).textbbox(xy, text, font=f, anchor=anchor); p = 46; b = (max(0, int(x0) - p), max(0, int(y0) - p), min(W, int(x1) + p), min(H, int(y1) + p)); g = Image.new("RGB", (b[2] - b[0], b[3] - b[1])); ImageDraw.Draw(g).text((xy[0] - b[0], xy[1] - b[1]), text, font=f, fill=tuple(int(c * .6) for c in col), anchor=anchor); g = g.resize((g.width // 4, g.height // 4)).filter(ImageFilter.GaussianBlur(5)).resize(g.size)
    im.paste(ImageChops.add(im.crop(b), g), b[:2]); ImageDraw.Draw(im).text(xy, text, font=f, fill=col, anchor=anchor)


def one(t, P, label):
    if ("g", label) not in KEEP: b = ground(); D = dial(430, label); b.paste(D, (W // 2 - 430, H // 2 - 430), D); KEEP["g", label] = b
    im = KEEP["g", label].copy(); needle(im, W // 2, H // 2, 430, path(t, P)); return im


def screen(t, P, label="DRILL PIPE PRESSURE"):
    """A number on a dark screen."""
    if "s" not in KEEP: b = ground(700, (20, 26, 24)); ImageDraw.Draw(b).rounded_rectangle((250, 170, W - 250, H - 170), 26, fill=(7, 10, 10), outline=(52, 58, 60), width=5); KEEP["s"] = b
    im = KEEP["s"].copy(); d = ImageDraw.Draw(im); v = path(t, P); e = P[-1][1]; d.text((W // 2, 285), label, font=T(50), fill=DIM, anchor="mm"); glow(im, (W // 2, 545), f"{round(v) if abs(v - e) > 6 else e:,}", T(330, MONO), AMB); d.text((W // 2, 800), "PSI", font=T(62), fill=AMB, anchor="mm"); return im


def two(t):
    if "two" not in KEEP:
        b = ground()
        for x, l in ((500, "DRILL PIPE"), (1420, "KILL LINE")): D = dial(370, l); b.paste(D, (x - 370, 100), D)
        KEEP["two"] = b
    im = KEEP["two"].copy(); needle(im, 500, 470, 370, path(t, [(0, 1400), (20, 1400)])); needle(im, 1420, 470, 370, 0); glow(im, (500, 950), "1,400", T(104, MONO), AMB); glow(im, (1420, 950), "0", T(104, MONO), GRN); return im


def graph(t, mode):
    """The driller's screen. Only one line of it matters."""
    if "gr" not in KEEP:
        b = ground(700, (16, 24, 24)); d = ImageDraw.Draw(b); d.rectangle((160, 130, W - 160, H - 130), fill=(6, 10, 11), outline=(50, 60, 62), width=4)
        for x in range(160, W - 159, 160): d.line((x, 130, x, H - 130), fill=(20, 32, 33), width=2)
        for y in range(130, H - 129, 102): d.line((160, y, W - 160, y), fill=(20, 32, 33), width=2)
        KEEP["gr"] = b
    im = KEEP["gr"].copy(); d = ImageDraw.Draw(im); X = lambda q: 200 + q * (W - 420); q1 = .12 + .84 * min(1, t / 9); wob = lambda q, a=3: a * math.sin(q * 90) + a * .6 * math.sin(q * 211)
    def line(f, col, w=7, dash=False):
        p = [(X(q / 300), f(q / 300)) for q in range(0, int(q1 * 300) + 1)]
        if dash: [d.line(p[i:i + 7], fill=col, width=w) for i in range(0, len(p), 12)]
        else: d.line(p, fill=col, width=w, joint="curve")
        return p[-1]
    if mode == "crept": line(lambda q: 300 + wob(q, 5), (70, 110, 150), 5); line(lambda q: 420 + 26 * math.sin(q * 9) + wob(q), (90, 120, 90), 5); e = line(lambda q: 800 - 120 * q ** 1.7 + wob(q, 2), AMB, 6)
    elif mode == "up":
        line(lambda q: 520 + 300 * q, DIM, 5, True); e = line(lambda q: 520 + 217 * min(q, .3) - 300 * max(0, q - .3) + wob(q), AMB, 9)
        if t > 3.5: d.text((X(.97), 850), "SHOULD FALL", font=T(40), fill=(150, 158, 164), anchor="rm"); d.text((X(.97), 262), "WENT UP", font=T(40), fill=AMB, anchor="rm")
    else: e = line(lambda q: 780 - 420 * ease(q) + wob(q, 2), AMB, 9); d.text((X(.02), 215), "PUMPS OFF", font=T(54), fill=(190, 196, 200), anchor="lm"); glow(im, (X(.8), 850), f"+{round(246 * ease(q1 / .96))} PSI", T(92, MONO), AMB); d = ImageDraw.Draw(im)
    d.ellipse((e[0] - 13, e[1] - 13, e[0] + 13, e[1] + 13), fill=(255, 226, 170)); return im


def clock(t):
    if "c" not in KEEP: KEEP["c"] = ground(600, (30, 18, 14))
    im = KEEP["c"].copy(); glow(im, (W // 2, H // 2), "9:02" if t % 1 < .55 else "9 02", T(400, MONO), RED); return im


PARTS = [("falls to zero and stays", 10, lambda t: one(t, [(0, 1150), (.4, 1150), (3.2, 0)], "")), ("comes back up", 10, lambda t: one(t, [(0, 0), (.3, 0), (8, 1240)], "")),
         ("stops at 266", 10, lambda t: screen(t, [(0, 640), (1.6, 266)])), ("jumps to 1,262", 10, lambda t: screen(t, [(0, 266), (1.1, 266), (2.3, 1262)])), ("climbs to 773", 10, lambda t: screen(t, [(0, 0), (.4, 0), (3, 773)])),
         ("1,000, 1,200, 1,400", 12, lambda t: screen(t, [(0, 773), (.9, 1000), (1.3, 1000), (2.2, 1200), (2.7, 1200), (3.8, 1400)])), ("stays at 1,400", 10, lambda t: one(t, [(0, 1400), (20, 1400)], "DRILL PIPE")),
         ("two pipes", 12, two), ("goes up while pumping", 12, lambda t: graph(t, "up")), ("pumps off, up 246", 12, lambda t: graph(t, "off")), ("it crept", 12, lambda t: graph(t, "crept")), ("two past nine", 8, clock)]


def frame(t):
    for n, d, f in PARTS:
        if t < d - 1e-6: return f(t)
        t -= d
    return f(d)


def raw(i): return frame(i / FPS).tobytes()


if __name__ == "__main__":
    out = Path(sys.argv[1]); at = 0
    for n, d, _ in PARTS: print(f"{at:4d}  {n}"); at += d
    if out.suffix == ".jpg":
        I = [frame(float(a)).resize((640, 360)) for a in sys.argv[2:]]; S = Image.new("RGB", (1920, 360 * -(-len(I) // 3))); [S.paste(i, (k % 3 * 640, k // 3 * 360)) for k, i in enumerate(I)]; S.save(out, quality=85); sys.exit()
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "21", "-preset", "slow", "-pix_fmt", "yuv420p", "-g", "30", "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    from multiprocessing import Pool
    with Pool() as pool: [p.stdin.write(b) for b in pool.imap(raw, range(at * FPS), 8)]
    p.stdin.close(); p.wait(); print("ready", out.stat().st_size)
