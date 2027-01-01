"""The picture. Stock footage gets a dark, worn old-TV look so nobody mistakes it for the real thing; real photos and film stay clear, in colour, with their source typed on them.
Everything is drawn with OpenCV, so a normal computer renders close to real time."""
import json, math, os, re, subprocess
from multiprocessing import Process
from pathlib import Path
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from .config import ROOT, CACHE, CFG
CHANNEL = CFG["channel"]
W, H, FPS = 1920, 1080, 30
FD = ROOT / "assets" / "fonts"; rs = np.random.RandomState
ease = lambda t: 1 - (1 - min(1, max(0, t))) ** 3; io = lambda t: (lambda q: q * q * (3 - 2 * q))(min(1, max(0, t)))


def font(n, sz, wt=None):
    f = ImageFont.truetype(str(FD / f"{n}.ttf"), int(sz))
    if wt:
        try: f.set_variation_by_axes([wt])
        except Exception: pass
    return f


def lut(gain=(1, 1, 1), gamma=1.0, lift=(0, 0, 0), con=1.0):  # BGR
    x = np.arange(256) / 255; o = []
    for g, l in zip(gain, lift): y = np.clip(x, 0, 1) ** gamma; y = np.clip((y - .5) * con + .5, 0, 1); o.append(np.clip(y * g * (1 - l) + l, 0, 1))
    return (np.stack(o, 1) * 255).astype(np.uint8)[:, None, :].transpose(1, 0, 2)


TINT = {"cold": lut((1.12, .98, .86), 1.18, (.035, .02, .01), 1.18), "warm": lut((.74, .95, 1.12), 1.15, (.01, .012, .03), 1.15), "green": lut((.92, 1.06, .86), 1.2, (.02, .03, .01), 1.15), "soft": lut((.84, .98, 1.08), .98, (.02, .02, .03), 1.04), "red": lut((.7, .78, 1.16), 1.25, (.01, .01, .03), 1.2)}
CLEAR = lut((1.0, 1.0, 1.02), 1.02, (.012, .008, .006), 1.08)


def _masks():
    y, x = np.mgrid[0:H, 0:W].astype(np.float32); r = np.sqrt(((x - W / 2) / (W * .62)) ** 2 + ((y - H / 2) / (H * .66)) ** 2); v = np.clip(1.06 - r ** 2.4 * .82, .06, 1); ln = 1 - .17 * ((y.astype(int) % 4) < 2); s = np.clip(1.04 - r ** 3 * .4, .45, 1)
    b = np.clip((y - H * .62) / (H * .38), 0, 1) * .5; return [(np.repeat(m[..., None], 3, 2) * 255).astype(np.uint8) for m in (v * ln, s * (1 - b * .5), v)]


def _dust(k=14):
    o = []
    for i in range(k):
        r = rs(i + 5); m = np.zeros((H, W), np.uint8)
        for _ in range(r.randint(10, 26)): cv2.circle(m, (r.randint(W), r.randint(H)), r.randint(1, 4), int(r.randint(90, 230)), -1, cv2.LINE_AA)
        for _ in range(r.randint(1, 4)): p = np.cumsum(r.randn(14, 2) * 13, 0) + [r.randint(W), r.randint(H)]; cv2.polylines(m, [p.astype(np.int32)], False, int(r.randint(70, 170)), 1, cv2.LINE_AA)
        if i % 3 == 0: X = r.randint(W); cv2.line(m, (X, 0), (X + r.randint(-9, 9), H), 60, 1, cv2.LINE_AA)
        o.append(cv2.cvtColor(cv2.GaussianBlur(m, (3, 3), 0), cv2.COLOR_GRAY2BGR))
    return o


def _grain(k=8): return [cv2.cvtColor(np.clip(rs(90 + i).randn(H // 2, W // 2) * 9 + 128, 0, 255).astype(np.uint8).repeat(2, 0).repeat(2, 1), cv2.COLOR_GRAY2BGR) for i in range(k)]


_g = {}


def G(n):
    if n not in _g: _g[n] = dict(mask=_masks, dust=_dust, grain=_grain)[n]()
    return _g[n]


def bloom(im, a=.28, th=150):
    s = cv2.resize(im, (W // 8, H // 8), interpolation=cv2.INTER_AREA); s = cv2.GaussianBlur(cv2.subtract(s, (th,) * 3 + (0,)), (0, 0), 7); return cv2.add(im, cv2.resize(cv2.convertScaleAbs(s, alpha=a * 6), (W, H), interpolation=cv2.INTER_LINEAR))


def zoom(im, z, dx=0.0, dy=0.0, rot=0.0):
    M = cv2.getRotationMatrix2D((W / 2, H / 2), rot, z); M[0, 2] += dx; M[1, 2] += dy; return cv2.warpAffine(im, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)


def recon(im, tint, f, lum, old=False, top=200):
    """stock footage: dark, drained, scan lines, soft bloom, dust, a breath of flicker"""
    g = cv2.cvtColor(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR); k = .92 if tint == "soft" else .8; im = cv2.addWeighted(im, .25 if old else .62, g, .75 if old else .38, 0); ex = min(1.75, max(.5, (.38 if tint == "soft" else .33) / max(.05, lum)), 205 / max(60, top)) * (1 + .025 * math.sin(f * 1.7) + .015 * math.sin(f * 5.3)); im = cv2.convertScaleAbs(im, alpha=ex); im = cv2.LUT(im, TINT[tint]); im = bloom(im, .3 if top < 170 else .16, 110)
    if tint != "soft": b = im.copy(); b[:, 3:, 2] = im[:, :-3, 2]; b[:, :-3, 0] = im[:, 3:, 0]; im = b
    im = cv2.multiply(im, G("mask")[2 if tint == "soft" else 0], scale=1 / 255); r = rs(f // 2 * 7 + 3); d = G("dust")[r.randint(14)]; d = d[::-1] if r.rand() < .5 else d; return cv2.add(im, cv2.convertScaleAbs(d, alpha=k * (.75 if r.rand() < .7 else .25)))


def clear(im, f): return cv2.addWeighted(cv2.multiply(cv2.LUT(im, CLEAR), G("mask")[1], scale=1 / 255), 1, G("grain")[f % 8], .16, -20)


def framed(im, f, bw=False, w=1500, h=844):
    """old film inside a rounded gate on black"""
    if bw: im = cv2.cvtColor(cv2.LUT(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (np.clip((np.arange(256) / 255) ** 1.1 * 1.12 - .02, 0, 1) * 235).astype(np.uint8)), cv2.COLOR_GRAY2BGR)
    k = f"gate{w}x{h}"
    if k not in _g: m = np.zeros((h, w), np.uint8); r = 46; cv2.rectangle(m, (r, 0), (w - r, h), 255, -1); cv2.rectangle(m, (0, r), (w, h - r), 255, -1); [cv2.circle(m, p, r, 255, -1, cv2.LINE_AA) for p in ((r, r), (w - r - 1, r), (r, h - r - 1), (w - r - 1, h - r - 1))]; _g[k] = cv2.cvtColor(cv2.GaussianBlur(m, (0, 0), 1.6), cv2.COLOR_GRAY2BGR)
    r = rs(f // 3); s = max(w / im.shape[1], h / im.shape[0]) * 1.03; q = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_LINEAR); y0, x0 = (q.shape[0] - h) // 2 + r.randint(-2, 3), (q.shape[1] - w) // 2 + r.randint(-1, 2); q = cv2.multiply(q[y0:y0 + h, x0:x0 + w], _g[k], scale=1 / 255); o = cv2.convertScaleAbs(cv2.resize(cv2.GaussianBlur(cv2.resize(im, (W // 16, H // 16)), (0, 0), 3), (W, H)), alpha=.16); y, x = (H - h) // 2, (W - w) // 2
    o[y:y + h, x:x + w] = cv2.add(cv2.multiply(o[y:y + h, x:x + w], 255 - _g[k], scale=1 / 255), q); r = rs(f // 2 + 40); return cv2.add(o, cv2.convertScaleAbs(G("dust")[r.randint(14)], alpha=.55)) if bw else o


# ------------------------------------------------------------------ pictures
def bars(p, t, d):
    """Black borders burnt into an old film: (top, bottom, left, right) to cut away."""
    c = cv2.VideoCapture(str(p)); m = None
    for k in (.1, .35, .6, .85):
        c.set(0, 1000 * (t + d * k)); ok, im = c.read()
        if ok: g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY); m = g if m is None else np.maximum(m, g)
    if m is None: return None
    h, w = m.shape; r = np.where(np.percentile(m, 80, axis=1) > 26)[0]; q = np.where(np.percentile(m, 80, axis=0) > 26)[0]
    if len(r) < h * .5 or len(q) < w * .5: return (0, h, int(w * .01), int(w * .99))
    return (max(0, r[0] + 3 if r[0] > 4 else r[0]), min(h, r[-1] - 2 if r[-1] < h - 5 else h), max(0, q[0] + 3 if q[0] > 3 else 0), min(w, q[-1] - 2 if q[-1] < w - 4 else w))


class Video:
    def __init__(s, path, t, n, sp=1.0, fy=.5, box=None, pre=None, crop=True):
        s.box = box; s.path, s.t, s.n, s.sp, s.fy, s.pre = path, t, n, sp, fy, pre; s.c = cv2.VideoCapture(str(path)); s.fps = s.c.get(5) or 30; s.tot = int(s.c.get(7)); s.c.set(0, max(0, t) * 1000); s.k = -1; s.im = None; s.crop = crop; s.lum = None
    def raw(s, i):
        want = int(i / FPS * s.fps * s.sp)
        while s.k < want:
            ok, im = s.c.read()
            if not ok: break
            s.k += 1; s.im = im
        if s.im is None: return np.zeros((H, W, 3), np.uint8)
        im = s.im if not s.box else s.im[s.box[0]:s.box[1], s.box[2]:s.box[3]]
        if s.pre: im = s.pre(im)
        if not s.crop: return im
        h, w = im.shape[:2]; z = max(W / w, H / h); ch, cw = min(h, int(round(H / z))), min(w, int(round(W / z))); y = int(min(max(s.fy * h - ch / 2, 0), h - ch)); x = (w - cw) // 2; im = im[y:y + ch, x:x + cw]; return im if im.shape[:2] == (H, W) else cv2.resize(im, (W, H), interpolation=cv2.INTER_LINEAR if z < 1.4 else cv2.INTER_CUBIC)


def vhs(im):
    im = im[6:-16, 8:-12]; y = cv2.cvtColor(im, cv2.COLOR_BGR2YCrCb); y[..., 1:] = cv2.convertScaleAbs(cv2.GaussianBlur(y[..., 1:], (0, 0), sigmaX=4, sigmaY=1.5), alpha=.46, beta=69.1); im = cv2.cvtColor(y, cv2.COLOR_YCrCb2BGR); return cv2.bilateralFilter(im, 5, 14, 3)


class Photo:
    """a still that moves in 3D"""
    MV = {"in": ((1.0, 0, 0, 0), (1.12, 0, 0, 1)), "out": ((1.15, 0, 0, 1), (1.02, 0, 0, 0)), "left": ((1.08, 1, 0, .3), (1.08, -1, 0, .3)), "right": ((1.08, -1, 0, .3), (1.08, 1, 0, .3)), "up": ((1.09, 0, 1, .3), (1.09, 0, -1, .3)), "arc": ((1.04, -.8, .25, 0), (1.13, .8, -.25, 1)), "fast": ((1.0, 0, 0, 0), (1.26, 0, 0, 1.6))}
    def __init__(s, path, n, mv="in", fx=.5, fy=.5, z=1.0):
        from . import photo
        im = cv2.imread(str(path)); h, w = im.shape[:2]; sc = max(W / w, H / h) * z; cw, ch = W / sc, H / sc; x0, y0 = min(max(fx * w - cw / 2, 0), w - cw), min(max(fy * h - ch / 2, 0), h - ch); k = min(1.0, 2600 / w) if sc < .74 else 1.0
        if k < 1: im = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA); x0, y0, cw, ch = x0 * k, y0 * k, cw * k, ch * k
        p = Path(path); dp = CACHE / "depthmap" / f"{p.stem}_{im.shape[1]}.png"; dp.parent.mkdir(parents=True, exist_ok=True)
        if not dp.exists(): t = dp.with_name(f"{os.getpid()}_{dp.name}"); cv2.imwrite(str(t), (photo.depth(im) * 255).astype(np.uint8)); t.rename(dp)
        D = cv2.imread(str(dp), 0).astype(np.float32) / 255; gx, gy = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32)); s.u, s.v = (gx - W / 2) / W, (gy - H / 2) / W; s.near = cv2.remap(D, x0 + (gx + .5) * cw / W, y0 + (gy + .5) * ch / H, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) - .45; s.im, s.x0, s.y0, s.cw, s.ch, s.n = im, x0, y0, cw, ch, n; s.A, s.B = (np.array(q, float) for q in s.MV.get(mv, s.MV["in"]))
    def raw(s, i):
        t = i / max(1, s.n); t = io(t) * .35 + t * .65; z, cx, cy, p = s.A + (s.B - s.A) * t; q = z * (1 + s.near * float(.085 * p)); X = s.u / q + float(cx * .026) * (s.near + .15); Y = s.v / q + float(cy * .026) * (s.near + .15); return cv2.remap(s.im, (s.x0 + (X * W + W / 2) * float(s.cw / W)).astype(np.float32), (s.y0 + (Y * W + H / 2) * float(s.ch / H)).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


class Cards:
    """real photographs floating in the dark; the camera drifts past, each comes into focus in turn"""
    def __init__(s, paths, n, focus=None):
        s.n = n; s.C = []
        for i, p in enumerate(paths):
            im = cv2.imread(str(p)); h, w = im.shape[:2]; a = min(1.5, max(.72, w / h)); cw, ch = (w, int(w / a)) if w / h < a else (int(h * a), h); y = int((h - ch) * .12); im = im[y:y + ch, (w - cw) // 2:(w - cw) // 2 + cw]; hh = 760; im = cv2.resize(im, (int(hh * a), hh), interpolation=cv2.INTER_AREA); im = cv2.LUT(im, TINT["soft"]); s.C.append(cv2.copyMakeBorder(im, 9, 9, 9, 9, cv2.BORDER_CONSTANT, value=(214, 222, 228)))
        m = len(paths); r = rs(m * 7 + 1); s.P = [((i - (m - 1) / 2) * 900 + r.randint(-60, 60), r.randint(-70, 70), r.uniform(-7, 7)) for i in range(m)]; s.bg = np.zeros((H, W, 3), np.uint8); yy, xx = np.mgrid[0:H, 0:W]; s.bg[..., 2] = np.clip(34 - np.hypot(xx - W * .2, yy - H * .4) / 26, 5, 34); s.bg[..., 0] = np.clip(26 - np.hypot(xx - W * .8, yy - H * .6) / 30, 7, 26); s.bg[..., 1] = 6
    def raw(s, i):
        t = i / max(1, s.n); m = len(s.C); cam = (-(m - 1) / 2 + io(t) * (m - 1)) * 900; o = s.bg.copy(); L = []
        for j, (im, (x, y, r)) in enumerate(zip(s.C, s.P)): d = abs(x - cam) / 900; L.append((d, im, x, y, r))
        for d, im, x, y, r in sorted(L, key=lambda q: -q[0]):
            if d > 2.2: continue
            sc = (1.12 - .2 * min(2, d)) * (1 + .05 * t); h, w = im.shape[:2]; cx, cy = W / 2 + (x - cam) * (1.02 - .1 * d), H / 2 + y * (1 + d) + 18 * math.sin(i / 38 + x); a = math.radians(r + 1.5 * math.sin(i / 50 + x)); ry = max(-.5, min(.5, (x - cam) / 2600)); c = np.float32([[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]]) * sc; P = []
            for px, py in c: X, Y = px * math.cos(a) - py * math.sin(a), px * math.sin(a) + py * math.cos(a); zz = 1 + X * ry / 1100; P.append([cx + X * math.cos(ry) / zz, cy + Y / zz])
            M = cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]), np.float32(P)); b = min(1, d * 1.15) * 15; q = cv2.GaussianBlur(cv2.resize(im, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA), (0, 0), max(.3, b / 2)) if b > 1.2 else im
            if q is not im: M = M @ np.diag([2, 2, 1]).astype(np.float64)
            wi = cv2.warpPerspective(q, M, (W, H), flags=cv2.INTER_LINEAR); ma = cv2.warpPerspective(np.full(q.shape[:2], 255, np.uint8), M, (W, H), flags=cv2.INTER_LINEAR); ma = cv2.GaussianBlur(ma, (0, 0), b / 3) if b > 3 else ma; ma = cv2.cvtColor(ma, cv2.COLOR_GRAY2BGR); o = cv2.add(cv2.multiply(o, 255 - ma, scale=1 / 255), cv2.multiply(cv2.convertScaleAbs(wi, alpha=max(.22, 1 - .62 * min(1, d))), ma, scale=1 / 255))
        return bloom(o, .2, 170)


class Doc:
    """a page from a real document: the quoted line typed out, the important words marked by hand"""
    def __init__(s, a, n):
        t, src, hl = (a + ["", ""])[:3]; s.n = n; w, h = 1560, 1120; r = rs(len(t)); pg = Image.fromarray(np.clip(np.stack([cv2.GaussianBlur(r.randn(h, w).astype(np.float32), (0, 0), 1.2) * 9 + v + cv2.GaussianBlur(r.randn(h // 40 + 1, w // 40 + 1).astype(np.float32), (0, 0), 1).repeat(40, 0)[:h].repeat(40, 1)[:, :w] * 5 for v in (226, 219, 200)], -1), 0, 255).astype(np.uint8)); d = ImageDraw.Draw(pg); f = font("CourierPrime-Regular", 30); d.text((130, 96), src.upper(), font=font("CourierPrime-Bold", 36), fill=(52, 46, 40)); d.line((130, 150, w - 130, 150), fill=(120, 110, 96), width=2)
        for y in list(range(190, 330, 40)) + list(range(850, 1090, 40)): d.text((130, y), " ".join("".join(r.choice(list("etaoinshrdlu"), r.randint(2, 9))) for _ in range(11))[: r.randint(58, 74)], font=f, fill=(104, 98, 90))
        g = np.array(pg); g[178:338] = cv2.GaussianBlur(g[178:338], (0, 0), 3.4); g[838:] = cv2.GaussianBlur(g[838:], (0, 0), 3.6); s.pg = cv2.cvtColor(g, cv2.COLOR_RGB2BGR); sz = 62 if len(t) < 90 else 54 if len(t) < 150 else 46; f = font("CourierPrime-Bold", sz); L = [[]]; x = 0; sp = f.getlength(" "); s.W = []; ws = t.split(); nz = lambda z: re.sub(r"[^a-z0-9]", "", z.lower()); hs = [nz(z) for z in hl.split()]; at = next((i for i in range(len(ws)) if hs and [nz(z) for z in ws[i:i + len(hs)]] == hs), -9)
        lines = 1; pos = []
        for i, z in enumerate(ws):
            q = f.getlength(z)
            if x + q > w - 280: x = 0; lines += 1
            pos.append((x, lines - 1, q)); x += q + sp
        y0 = 590 - lines * sz * 1.5 / 2; s.sz = sz; s.W = [(z, 140 + p[0], y0 + p[1] * sz * 1.5, p[2] + sp, at <= i < at + len(hs)) for i, (z, p) in enumerate(zip(ws, pos))]; s.f = f; s.hl0 = max(.9, min(n / FPS * .5, 2.4)); s.done = -1; s.cur = s.pg.copy(); s.r = r.uniform(-2.2, 2.2); s.bg = None
    def raw(s, i):
        t = i / FPS; k = min(len(s.W), int(t / max(.6, s.hl0 - .3) * len(s.W)) + 1); hot = [q for q in s.W if q[4]]; hk = ease((t - s.hl0) / .7); key = (k, round(hk, 2))
        if key != s.done:
            s.done = key; im = s.pg.copy()
            if hk > 0 and hot:
                tot = sum(q[3] for q in hot); left = tot * hk; m = np.full(im.shape, 255, np.uint8)
                for z, x, y, w, _ in hot:
                    c = min(w + 4, left); left -= w
                    if c > 0: cv2.fillPoly(m, [np.int32([[x - 8, y + 4], [x + c, y - 1], [x + c + 5, y + s.sz * 1.08], [x - 5, y + s.sz * 1.13]])], (70, 214, 255), cv2.LINE_AA)
                im = cv2.multiply(im, cv2.GaussianBlur(m, (0, 0), 1.2), scale=1 / 255)
            p = Image.fromarray(im[..., ::-1]); d = ImageDraw.Draw(p); [d.text((x, y), z, font=s.f, fill=(30, 26, 24)) for z, x, y, w, _ in s.W[:k]]; s.cur = np.array(p)[..., ::-1].copy()
        q = i / max(1, s.n); h, w = s.cur.shape[:2]; z = 1.02 + .1 * io(q); a = math.radians(s.r * (1 - .4 * q)); P = []
        for px, py in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)): X, Y = (px * math.cos(a) - py * math.sin(a)) * z, (px * math.sin(a) + py * math.cos(a)) * z; k2 = 1 + (-Y * .00016 - X * .00005); P.append([W / 2 + X / k2, H / 2 + 6 + Y / k2])
        M = cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]), np.float32(P)); o = cv2.warpPerspective(s.cur, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(16, 20, 26)); o = cv2.multiply(o, G("mask")[2], scale=1 / 255); return cv2.convertScaleAbs(o, alpha=.92)


class Map:
    def __init__(s, a, n):
        s.a, s.n = a, n; T = json.loads((ROOT / "engine" / "data" / "us.json").read_text()); tr = T["transform"]; arcs = []
        for A in T["arcs"]: p = np.cumsum(np.array(A, float), 0); arcs.append(p * tr["scale"] + tr["translate"])
        def ring(R): return np.concatenate([arcs[i] if i >= 0 else arcs[~i][::-1] for i in R])
        s.S = {}
        for g in T["objects"]["states"]["geometries"]: P = [g["arcs"]] if g["type"] == "Polygon" else g["arcs"]; s.S[g["properties"]["name"]] = [ring(r) for q in P for r in q[:1]]
        geo = np.abs(next(iter(s.S.values()))[0]).max() < 200
        if geo:
            pr = lambda p: (lambda lo, la: np.stack([(lo + 96) * math.cos(math.radians(38)) * 14, -(la - 38) * 14.4], 1))(p[:, 0], p[:, 1]); s.S = {k: [pr(r) for r in v] for k, v in s.S.items() if k not in ("Alaska", "Hawaii", "Puerto Rico", "Guam", "American Samoa", "United States Virgin Islands", "Commonwealth of the Northern Mariana Islands")}
        m = max(s.S[a[0]], key=len); q = cv2.moments(np.float32((m - m.min(0)) / np.ptp(m) * 1000)); s.c = np.array([q["m10"], q["m01"]]) / q["m00"] / 1000 * np.ptp(m) + m.min(0); allp = np.concatenate([r for v in s.S.values() for r in v]); s.mid = (allp.min(0) + allp.max(0)) / 2; s.k0 = 1500 / np.ptp(allp[:, 0]); s.k1 = min(5.2 * s.k0, 620 / np.ptp(m, 0).max()); s.fl = font("Jost", 44, 600); s.fs = font("Jost", 34, 400)
    def raw(s, i):
        t = i / FPS; q = io(t / min(1.6, s.n / FPS * .8)); k = s.k0 * (s.k1 / s.k0) ** (q * .8); c = s.mid + (s.c - s.mid) * q; o = np.zeros((H, W, 3), np.uint8); o[:] = (20, 15, 12); hot = ease((t - .25) / .5)
        for n, R in s.S.items():
            P = [np.int32((r - c) * k + [W / 2, H / 2]) for r in R]; cv2.fillPoly(o, P, (int(38 + (28 - 38) * hot), int(32 + (22 - 32) * hot), int(30 + 150 * hot)) if n == s.a[0] else (38, 32, 30), cv2.LINE_AA); cv2.polylines(o, P, True, (74, 64, 60), 1, cv2.LINE_AA)
        r = (i % 34) / 34; x, y = int(W / 2 + (s.c - c)[0] * k), int(H / 2 + (s.c - c)[1] * k); cv2.circle(o, (x, y), int(10 + 64 * r), (90, 110, 255), 2, cv2.LINE_AA); cv2.circle(o, (x, y), 8, (235, 240, 255), -1, cv2.LINE_AA); o = bloom(o, .25, 120); p = Image.fromarray(o[..., ::-1]); d = ImageDraw.Draw(p); a = int(255 * ease((t - .35) / .4)); d.text((x + 34, y - 58), s.a[0], font=s.fl, fill=(a, a, a)); d.text((x + 34, y - 6), s.a[1] if len(s.a) > 1 else "", font=s.fs, fill=(int(a * .8), int(a * .72), int(a * .66))); return cv2.multiply(np.array(p)[..., ::-1].copy(), G("mask")[0], scale=1 / 255)


class Black:
    def __init__(s, n): s.z = np.zeros((H, W, 3), np.uint8)
    def raw(s, i): r = rs(i // 2 + 11); return cv2.convertScaleAbs(G("dust")[r.randint(14)], alpha=.22)


# ------------------------------------------------------------------ text: small, quiet, never the same block letters
def sprite(lines, pad=60):
    """[(text, font, rgb, letterspace)] drawn once with a soft glow. Returns premultiplied BGR and alpha."""
    ws = [sum(f.getlength(c) + ls for c in t) for t, f, _, ls in lines]; hs = [int(f.size * 1.32) for _, f, _, _ in lines]; w, h = int(max(ws)) + pad * 2, sum(hs) + pad * 2; I = Image.new("RGBA", (w, h)); d = ImageDraw.Draw(I); y = pad; X = []
    for (t, f, c, ls), hh in zip(lines, hs):
        x = pad
        for ch in t: d.text((x, y), ch, font=f, fill=c + (255,)); x += f.getlength(ch) + ls; X.append((x, y, hh))
        y += hh
    sh = Image.new("RGBA", (w, h)); sh.putalpha(I.getchannel("A").filter(ImageFilter.GaussianBlur(14)).point(lambda v: min(255, int(v * 1.5)))); o = np.array(Image.alpha_composite(sh, I)).astype(np.float32); a = o[..., 3:] / 255; return (o[..., 2::-1] * a).astype(np.uint8), np.repeat((a * 255).astype(np.uint8), 3, 2), X


def put(o, sp, x, y, a=1.0, x1=None, blur=0, scale=1.0):
    c, m, _ = sp
    if x1 is not None: c, m = c[:, :x1], m[:, :x1]
    if scale != 1: c, m = cv2.resize(c, None, fx=scale, fy=scale), cv2.resize(m, None, fx=scale, fy=scale)
    if blur > .4: c, m = cv2.GaussianBlur(c, (0, 0), blur), cv2.GaussianBlur(m, (0, 0), blur)
    if a < .995: c, m = cv2.convertScaleAbs(c, alpha=max(0, a)), cv2.convertScaleAbs(m, alpha=max(0, a))
    x, y = int(x), int(y); h, w = c.shape[:2]; X0, Y0, X1, Y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if X1 <= X0 or Y1 <= Y0: return o
    c, m = c[Y0 - y:Y1 - y, X0 - x:X1 - x], m[Y0 - y:Y1 - y, X0 - x:X1 - x]; o[Y0:Y1, X0:X1] = cv2.add(cv2.multiply(o[Y0:Y1, X0:X1], 255 - m, scale=1 / 255), c); return o


class Text:
    def __init__(s, e, style):
        s.k = e["k"]; s.a = e["a"]; s.t0, s.t1 = e["start"], e["end"]; w = (240, 238, 232); s.st = style
        if s.k == "t": p = [q.strip() for q in s.a[0].split("/")]; s.L = [(p[0], font("Jost", 62, 600), w, 1.5)] + [(q, font("Jost", 42, 500), (226, 176, 100), 2.0) for q in p[1:]]; s.sp = sprite(s.L); s.n = sum(len(q[0]) for q in s.L)
        else:
            tx = s.a[0]; big = len(tx) <= 9
            if tx[0] == '"': s.mode = "quote"; tx = "\u201c" + tx.strip('"') + "\u201d"; words, L = tx.split(), [""]
            elif re.match(r"^\d", tx): s.mode = "number"; words, L = [tx], [""]
            else: s.mode = "say"; words, L = tx.split(), [""]
            for q in words: L[-1:] = [(L[-1] + " " + q).strip()] if len(L[-1]) + len(q) < 24 else [L[-1], q]
            f = font("PlayfairDisplay-Italic", 116, 500) if s.mode == "quote" else font("Jost", min(250, int(250 * 1480 / max(1, font("Jost", 250, 200).getlength(tx)))), 200) if s.mode == "number" else font("Jost", 136 if big else 112, 500); s.L = [(q, f, (246, 240, 228) if s.mode != "number" else (255, 214, 150), 0 if s.mode == "quote" else 2 if s.mode == "say" else -4) for q in L]; s.sp = sprite(s.L, 90); s.n = sum(len(q) for q in L)
    def draw(s, o, t, on_black):
        q = t - s.t0; out = min(1, max(0, (s.t1 - t) / .28)); c, m, X = s.sp; h, w = c.shape[:2]
        if s.k == "t":
            n = min(s.n, int(q / .045)); x, y = 96 - 60, H - 96 - h + 60; a = out
            if n < s.n:  # typed, letter by letter, with a cursor
                b = o; done = 0; yy = 0; pad = 60; cx, cy, hh = X[max(0, n - 1)] if n else (pad, pad, 60); first = len(s.L[0][0]); L1 = int(s.L[0][1].size * 1.32) + pad
                if n <= first: put(o, (c[:L1], m[:L1], 0), x, y, a, x1=int(cx) + 2 if n else 1)
                else: put(o, (c[:L1], m[:L1], 0), x, y, a); put(o, (c[L1:], m[L1:], 0), x, y + L1, a, x1=int(cx) + 2)
                cv2.rectangle(o, (int(x + cx + 5), int(y + cy + 8)), (int(x + cx + 8), int(y + cy + hh - 8)), (92, 160, 236), -1); return o
            put(o, s.sp, x, y, a)
            if out == 1 and int(q * 2.2) % 2 == 0 and q < 3: cx, cy, hh = X[-1]; cv2.rectangle(o, (int(x + cx + 5), int(y + cy + 8)), (int(x + cx + 8), int(y + cy + hh - 8)), (92, 160, 236), -1)
            return o
        z = 1 + .035 * min(1, q / 3); cen = on_black or s.st == "c"; x = (W - w * z) / 2 if cen else 130 - 90; y = (H - h * z) / 2 if cen else H - 150 - h + 90
        if s.mode == "say" and on_black and s.n < 16:  # typed on black
            n = min(s.n, int(q / .06)); cx, cy, hh = X[max(0, n - 1)] if n else (90, 90, 130); put(o, s.sp, x, y, out, x1=int(cx) + 3 if n else 1); cv2.rectangle(o, (int(x + cx + 8), int(y + cy + 20)), (int(x + cx + 12), int(y + cy + hh - 14)), (60, 60, 230), -1) if (n < s.n or int(q * 2.2) % 2 == 0) and out == 1 else None; return o
        e = ease(q / .55); return put(o, s.sp, x, y, e * out, blur=(1 - e) * 22, scale=z)


def titlecard(o, t, a, d):
    k = "ttl" + a[0]
    if k not in _g: n = int(210 * min(1, 1560 / font("PlayfairDisplay-Italic", 210, 600).getlength(a[0]))); _g[k] = (sprite([(a[0], font("PlayfairDisplay-Italic", n, 600), (250, 238, 214), 2)], 140), sprite([(a[1].upper(), font("Jost", 34, 500), (214, 178, 120), 13)], 60), sprite([(CHANNEL.upper() + " PRESENTS", font("Jost", 26, 400), (190, 186, 178), 11)], 50))
    A, B, C = _g[k]; e = ease((t - .75) / .9); out = min(1, max(0, (d - t) / .5)); z = 1.06 - .05 * ease(t / d); put(o, C, (W - C[0].shape[1]) / 2, 300, ease((t - .3) / .8) * out)
    h, w = A[0].shape[:2]; put(o, A, (W - w * z) / 2, H / 2 - h * z / 2 - 10, e * out, blur=(1 - e) * 30, scale=z); x = int(W / 2 - 330 * ease((t - 1.5) / .9)); cv2.line(o, (x, 690), (W - x, 690), (92, 150, 214), 2, cv2.LINE_AA) if t > 1.5 and out > .5 else None; put(o, B, (W - B[0].shape[1]) / 2, 690, ease((t - 1.9) / .8) * out); return o


# ------------------------------------------------------------------ transitions. p goes 0..1 across the cut
def mblur(im, k, vert=False):
    s = cv2.resize(im, (W // 4, H // 4), interpolation=cv2.INTER_AREA); k = max(1, int(k / 4)); return cv2.resize(cv2.blur(s, (1, k) if vert else (k, 1)), (W, H), interpolation=cv2.INTER_LINEAR)


def _noise(seed):
    k = f"n{seed}"
    if k not in _g: r = rs(seed); n = sum(cv2.resize(r.rand(2 ** i * 3, 2 ** i * 5).astype(np.float32), (W // 4, H // 4), interpolation=cv2.INTER_CUBIC) / 2 ** i for i in range(1, 6)); n -= n.min(); _g[k] = n / n.max()
    return _g[k]


def trans(k, A, B, p, seed=0):
    q = p; hi = 1 - abs(2 * p - 1); S = A if p < .5 else B
    if k == "punch": return zoom(B, 1 + .09 * (1 - ease(p)))
    if k == "rgb":
        o = S.copy(); d = int(46 * hi) + 2; o[:, d:, 2] = S[:, :-d, 2]; o[:, :-d, 0] = S[:, d:, 0]; r = rs(int(p * 99) + seed)
        for _ in range(7): y, h, x = r.randint(H - 90), r.randint(8, 80), r.randint(-90, 90); o[y:y + h] = np.roll(o[y:y + h], x, 1)
        return cv2.convertScaleAbs(o, alpha=1 + .45 * hi)
    if k in ("whipl", "whipr", "whipu", "whipd"):
        v = k[-1] in "ud"; e = io(p); s = -1 if k[-1] in "lu" else 1; L = H if v else W; x = int(e * L); a, b = (A, B); o = np.empty_like(A)
        if v: (o.__setitem__(slice(0, L - x), a[x:]), o.__setitem__(slice(L - x, L), b[:x])) if s < 0 else (o.__setitem__(slice(x, L), a[:L - x]), o.__setitem__(slice(0, x), b[L - x:]))
        elif s < 0: o[:, :L - x] = a[:, x:]; o[:, L - x:] = b[:, :x]
        else: o[:, x:] = a[:, :L - x]; o[:, :x] = b[:, L - x:]
        return mblur(o, 260 * hi + 4, v)
    if k == "burn":
        n = _noise(3 + seed % 4); e = np.clip((n - (1.25 - p * 1.7)) * 5, 0, 1); m = cv2.resize(e, (W, H)); g = cv2.resize(np.clip(1 - np.abs((n - (1.25 - p * 1.7)) * 5 - .5) * 1.1, 0, 1), (W, H)); o = (A * (1 - m[..., None]) + B * m[..., None]).astype(np.uint8); f = np.stack([g * 60, g * 150, g * 255], -1).astype(np.uint8); return cv2.add(o, cv2.convertScaleAbs(cv2.add(f, cv2.resize(cv2.GaussianBlur(cv2.resize(f, (W // 8, H // 8)), (0, 0), 14), (W, H))), alpha=1.2 * min(1, hi * 2)))
    if k == "ink": n = _noise(9 + seed % 3); m = cv2.resize(np.clip((n - (1.15 - p * 1.4)) * 9, 0, 1), (W, H))[..., None]; return (A * (1 - m) + B * m).astype(np.uint8)
    if k == "dip": return cv2.convertScaleAbs(S, alpha=abs(2 * p - 1) ** 1.3)
    if k == "slats":
        o = A.copy(); n = 9; w = W // n + 1
        for i in range(n): e = io(p * 1.7 - i / n * .7); y = int((1 - e) * H); x0, x1 = i * w, min(W, i * w + w); up = i % 2; o[(slice(0, H - y) if up else slice(y, H)), x0:x1] = B[(slice(y, H) if up else slice(0, H - y)), x0:x1]; cv2.line(o, (x0, 0), (x0, H), (8, 8, 8), 5)
        return o
    if k == "through": return cv2.convertScaleAbs(mblur(zoom(A, 1 + 1.3 * io(p * 2)), 60 * hi) if p < .5 else mblur(zoom(B, 1.7 - .7 * ease(p * 2 - 1)), 60 * hi), alpha=1 + .25 * hi)
    if k == "flash": return cv2.addWeighted(S, 1 - .92 * hi ** 1.4, np.full_like(S, (228, 242, 255)), .92 * hi ** 1.4, 0)
    if k == "tvoff":
        o = np.zeros_like(A)
        if p < .5: e = io(p * 2); h = max(4, int(H * (1 - e) ** 1.6)); w = W if e < .8 else max(8, int(W * (1 - (e - .8) * 5))); y, x = (H - h) // 2, (W - w) // 2; o[y:y + h, x:x + w] = cv2.convertScaleAbs(cv2.resize(A, (w, h), interpolation=cv2.INTER_AREA), alpha=1 + e * 2.2, beta=e * 70); return o
        return cv2.convertScaleAbs(B, alpha=ease(p * 2 - 1.1))
    if k == "roll":
        e = p * 2.0; y = int((e % 1) * H); C = np.concatenate([S[y:], np.zeros((26, W, 3), np.uint8), S[:y]])[:H]; return cv2.convertScaleAbs(mblur(C, 90 * hi + 2, True), alpha=1.1)
    if k == "slide":
        e = ease(p); x = int((1 - e) * W); o = cv2.convertScaleAbs(A, alpha=1 - .6 * e); o[:, x:] = B[:, :W - x]; g = min(x, 70)
        if g > 1: o[:, x - g:x] = (o[:, x - g:x] * np.linspace(1, .25, g)[None, :, None]).astype(np.uint8)
        return o
    if k == "fade": e = io(p); return cv2.addWeighted(A, 1 - e, B, e, 0)
    if k == "spin": return cv2.convertScaleAbs(mblur(zoom(S, 1.25 + .5 * hi, rot=(38 if p < .5 else -38) * hi), 120 * hi + 2), alpha=1)
    return B


LEN = dict(punch=.2, rgb=.24, whipl=.34, whipr=.34, whipu=.34, whipd=.34, burn=.9, ink=.75, dip=.9, slats=.7, through=.4, flash=.34, tvoff=.7, roll=.42, slide=.45, fade=.9, spin=.42)
SIDE = dict(punch=0.0, flash=.5, slide=0.0)  # how much of the move happens before the cut


# ------------------------------------------------------------------ the film
def tint(sc): return {"open": "cold", "thenight": "warm", "theroom": "warm", "morning": "cold", "launch": "cold", "letters": "soft", "bobafter": "cold", "last": "cold", "warnings": "green"}.get(sc, "cold")


def source(e, src):
    n = int(round((e["end"] - e["start"]) * FPS)) + 20; k = e["k"]; a = e.get("a", [])
    if k in ("s", "old"):
        c = e.get("clip")
        if not c: return Black(n)
        p = src[c["id"]]; d = c["dur"]; need = n / FPS
        if c["id"].startswith("ia:"): return Video(p, c["t"], n, min(1.0, max(.45, d / need)), .36, bars(p, c["t"], d))  # old film: a cut-free stretch that starts exactly at t
        t = max(0, min(c["t"] - min(1.2, need * .3), d - need - .1)); v = Video(p, t, n, min(1.0, max(.5, (d - .15) / need)) if d < need + .2 else 1.0); return v
    if k == "p": pr = (a + ["in"])[1]; q = re.findall(r"[\d.]+", a[2]) if len(a) > 2 else []; fx, fy = (float(q[0]), float(q[1])) if len(q) > 1 else (.5, .45); z = float(a[3]) if len(a) > 3 else 1.0; return Photo(src[a[0]], n, "in" if e.get("sub") else pr, fx, fy, z * (1.45 if e.get("sub") else 1))
    if k == "f": i, t = a[0].split("@"); fy = float(a[1]) if len(a) > 1 else .5; return Video(src[i], float(t), n, float(e.get("sp", 1)), fy, None, vhs)
    if k == "cards": return Cards([src[i] for i in a[0].split()], n)
    if k == "d": return Doc(a, n)
    if k == "map": return Map(a, n)
    return Black(n)


def frame(e, S, i, f, credit):
    """one finished picture of a shot, without text"""
    k = e["k"]; im = S.raw(i); q = i / max(1, (e["end"] - e["start"]) * FPS)
    if k in ("s", "old"):
        if isinstance(S, Black): return im
        ia = e["clip"]["id"].startswith("ia:")
        if S.lum is None: S.lum = float(im[::8, ::8].mean()) / 255; S.hi = float((im[::8, ::8].max(2) > 205).mean()); S.top = float(np.percentile(im[::8, ::8].max(2), 97))
        im = zoom(im, 1.015 + (.05 * q if e["n"] % 2 else .05 * (1 - q)), 0, 0); return framed(cv2.convertScaleAbs(im, alpha=min(2.0, .27 / max(.05, S.lum), max(1, 235 / max(60, S.top)))) if S.lum < .22 else im, f, True) if k == "old" or (ia and (e["n"] % 3 or S.hi > .1)) else recon(im, tint(e["scene"]), f, S.lum, ia, S.top)
    if k == "p": return put(clear(im, f), credit(e), 0, 0) if False else clear(im, f)
    if k == "f": im = cv2.LUT(im, CLEAR); return cv2.multiply(zoom(im, 1.01 + .03 * q), G("mask")[1], scale=1 / 255)
    if k == "cards": r = rs(f // 2 + 9); return cv2.add(cv2.multiply(im, G("mask")[0], scale=1 / 255), cv2.convertScaleAbs(G("dust")[r.randint(14)], alpha=.45))
    return im


def _lane(plan, src, lanes, work, crf, only=None):
    cv2.setNumThreads(1); P = plan["shots"]; TX = [Text(e, e.get("st", "l")) for e in plan["texts"]]; cr = {}
    def credit(e):
        t = e.get("credit")
        if t and t not in cr: cr[t] = sprite([(t, font("Jost", 28, 400), (226, 222, 212), .8)], 20)
        return cr.get(t)
    for name, f0, f1 in lanes:
        op = {}; out = Path(work) / f"{name}.tmp.mp4"; ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-g", "60", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", str(out)], stdin=subprocess.PIPE)
        def pic(j, f):
            e = P[j]; s0 = int(round(e["start"] * FPS)) - 10
            if j not in op: op[j] = source(e, src); [op.pop(q) for q in list(op) if q < j - 1]
            return frame(e, op[j], max(0, f - s0), f, credit)
        for f in range(f0, f1):
            t = f / FPS; j = max(i for i, e in enumerate(P) if e["start"] <= t + 1e-6); im = None
            for a, b in ((j - 1, j), (j, j + 1)):
                if a < 0 or b >= len(P): continue
                k = P[b].get("tr"); d = LEN.get(k, 0); c = P[b]["start"]; s = SIDE.get(k, .5)
                if d and c - d * s <= t < c + d * (1 - s): p = min(1.0, max(0.0, (t - c + d * s) / d)); im = trans(k, pic(a, f), pic(b, f), p, b); break
            if im is None: im = pic(j, f)
            e = P[j]; q = t - e["start"]; im = im if im.flags["C_CONTIGUOUS"] and im.flags["WRITEABLE"] else im.copy()
            if e["k"] == "title": titlecard(im, q, e["a"], e["end"] - e["start"])
            if e["k"] == "end": endcard(im, q, e["a"], e["end"] - e["start"], plan)
            if e.get("ring") and .5 < q < e["end"] - e["start"] - .2: x, y, r = (float(v) for v in e["ring"].split()); g = ease((q - .5) / .5); cv2.ellipse(im, (int(x), int(y)), (int(r * 1.15), int(r)), -90, 0, 360 * g, (40, 40, 235), 6, cv2.LINE_AA)
            c = credit(e)
            if c and q > .15: put(im, c, W - c[0].shape[1] - 34, H - c[0].shape[0] - 20, .85 * min(1, (q - .15) / .3))
            for x in TX:
                if x.t0 <= t < x.t1: x.draw(im, t, e["k"] == "black")
            for h in plan.get("shakes", []):
                g = t - h[0]
                if 0 <= g < .5: a = h[1] * math.exp(-g * 7); im = zoom(im, 1 + a / 700, a * math.sin(g * 71), a * math.cos(g * 57))
            ff.stdin.write(im.tobytes())
        ff.stdin.close()
        if ff.wait(): raise SystemExit(1)
        out.rename(Path(work) / f"{name}.mp4"); print(f"[look] {name} done", flush=True)


def endcard(o, t, a, d, plan):
    if "endc" not in _g: _g["endc"] = (sprite([(CHANNEL, font("PlayfairDisplay-Italic", 150, 600), (250, 238, 214), 1)], 120), sprite([("NEXT:  " + a[0].upper(), font("Jost", 36, 500), (214, 178, 120), 6)], 60))
    A, B = _g["endc"]; e = ease((t - .4) / 1); put(o, A, (W - A[0].shape[1]) / 2, 380, e, blur=(1 - e) * 24); put(o, B, (W - B[0].shape[1]) / 2, 640, ease((t - 1.3) / .8)); return o


def film(plan, src, work, out, audio=None, workers=None, crf=20, span=None):
    work = Path(work); work.mkdir(parents=True, exist_ok=True); N = int(plan["dur"] * FPS); a, b = [int(v * FPS) for v in span] if span else (0, N); workers = workers or os.cpu_count(); blk = max(90, min(600, -(-(b - a) // (workers * 3)))); L = [(f"part{i:03d}", x, min(b, x + blk)) for i, x in enumerate(range(a, b, blk))]; [p.unlink() for p in work.glob("part*.mp4")]; ps = [Process(target=_lane, args=(plan, src, L[k::workers], str(work), crf)) for k in range(workers) if L[k::workers]]; [p.start() for p in ps]; [p.join() for p in ps]
    if any(p.exitcode for p in ps) or len(list(work.glob("part???.mp4"))) != len(L): raise SystemExit("the picture did not finish")
    (work / "parts.txt").write_text("".join(f"file '{n}.mp4'\n" for n, _, _ in L)); cmd = ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(work / "parts.txt")] + (["-ss", str(a / FPS), "-i", str(audio), "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "256k", "-t", f"{(b - a) / FPS:.3f}"] if audio else []) + ["-c:v", "copy", "-movflags", "+faststart", str(out)]; subprocess.run(cmd, check=True); return out
