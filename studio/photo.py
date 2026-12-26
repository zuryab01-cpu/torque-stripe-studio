"""Turns a still photograph into a moving 3D shot. The photo itself is never repainted: a small depth model (Depth Anything V2 Small, Apache-2.0) works
out what is near and what is far, and the camera then moves a little, so near things slide more than far things."""
import urllib.request
from pathlib import Path
import cv2, numpy as np
from .config import CACHE

URL = "https://github.com/fabio-sim/Depth-Anything-ONNX/releases/download/v2.0.0/depth_anything_v2_vits.onnx"
_s = None
W, H = 1920, 1080


def model():
    p = CACHE / "depth" / "depth_anything_v2_vits.onnx"; p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists(): print("[photo] downloading the depth model"); t = p.with_suffix(".part"); urllib.request.urlretrieve(URL, t); t.rename(p)
    return p


def _net():
    global _s
    if _s is None:
        import onnxruntime as ort
        _s = ort.InferenceSession(str(model()), providers=["CPUExecutionProvider"])
    return _s


def depth(im):
    """0 = far, 1 = near, same size as the picture."""
    x = cv2.resize(im, (518, 518), interpolation=cv2.INTER_AREA)[:, :, ::-1].astype(np.float32) / 255; x = (x - [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225]
    n = _net(); d = n.run(None, {n.get_inputs()[0].name: x.transpose(2, 0, 1)[None].astype(np.float32)})[0].squeeze(); lo, hi = np.percentile(d, [2, 98]); d = np.clip((d - lo) / (hi - lo + 1e-6), 0, 1).astype(np.float32)
    d = cv2.dilate(d, np.ones((7, 7), np.uint8)); return cv2.GaussianBlur(cv2.resize(d, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_CUBIC), (0, 0), im.shape[1] / 190)


MOVES = {  # start and end of: zoom, camera x, camera y, depth push
    "in": ((1.00, 0, 0, 0), (1.10, 0, 0, 1)), "out": ((1.13, 0, 0, 1), (1.01, 0, 0, 0)), "left": ((1.07, 1, 0, .3), (1.07, -1, 0, .3)), "right": ((1.07, -1, 0, .3), (1.07, 1, 0, .3)),
    "up": ((1.08, 0, 1, .3), (1.08, 0, -1, .3)), "down": ((1.08, 0, -1, .3), (1.08, 0, 1, .3)), "arc": ((1.03, -.8, .25, 0), (1.12, .8, -.25, 1)), "fast": ((1.0, 0, 0, 0), (1.24, 0, 0, 1.6)), "hold": ((1.03, -.3, 0, 0), (1.05, .3, 0, .3))}


def clip(src, out, n, move="in", fx=.5, fy=.5, zoom=1.0, amp=1.0, tilt=0, ease=True, q=93):
    """Writes n frames (30 fps) to out/00001.jpg... fx, fy = the point to frame (0..1). zoom 1 = the whole photo fills the screen; 2 = twice as close."""
    out = Path(out); out.mkdir(parents=True, exist_ok=True); im = src if isinstance(src, np.ndarray) else cv2.imread(str(src)); h, w = im.shape[:2]; s = max(W / w, H / h) * zoom; cw, ch = W / s, H / s
    x0 = min(max(fx * w - cw / 2, 0), w - cw); y0 = min(max(fy * h - ch / 2, 0), h - ch); sc = min(1.0, 2600 / w) if s < .74 else 1.0
    if sc < 1: im = cv2.resize(im, None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA); x0, y0, cw, ch = x0 * sc, y0 * sc, cw * sc, ch * sc
    D = depth(im); gx, gy = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32)); u, v = (gx - W / 2) / W, (gy - H / 2) / W
    d0 = cv2.remap(D, (x0 + (gx + .5) * cw / W).astype(np.float32), (y0 + (gy + .5) * ch / H).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE); near = d0 - .45
    A, B = np.array(MOVES[move][0], float), np.array(MOVES[move][1], float); AX = .026 * amp
    for k in range(n):
        t = k / max(1, n - 1); t = t * t * (3 - 2 * t) * .35 + t * .65 if ease else t; z, cx, cy, p = A + (B - A) * t; zz = z * (1 + near * .085 * p * amp); a = np.float32(np.deg2rad(tilt * (1 - t)))
        X, Y = u / zz + cx * AX * (near + .15), v / zz + cy * AX * (near + .15)
        if tilt: X, Y = X * np.cos(a) - Y * np.sin(a), X * np.sin(a) + Y * np.cos(a)
        mx = np.clip(x0 + (X * W + W / 2) * cw / W, 0, im.shape[1] - 1.01).astype(np.float32); my = np.clip(y0 + (Y * W + H / 2) * ch / H, 0, im.shape[0] - 1.01).astype(np.float32)
        cv2.imwrite(str(out / f"{k + 1:05d}.jpg"), cv2.remap(im, mx, my, cv2.INTER_CUBIC if s > .9 else cv2.INTER_AREA if False else cv2.INTER_LINEAR), [1, q])
    return n
