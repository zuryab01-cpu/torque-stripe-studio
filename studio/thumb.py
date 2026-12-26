"""Thumbnails from real photographs, built on what wins in this niche: one real picture, a face or the object itself, 2 to 5 huge words, one circle or arrow on the clue.
In episode.json:  "thumbs": [{"bg": {"p": "S86-38989", "fx": .5, "fy": .4, "z": 1.1}, "cut": {"p": "S85-41239", "x": 860, "y": 40, "h": 760},
                              "words": [{"t": "They were", "x": 40, "y": 420, "sz": 130}, {"t": "warned", "x": 40, "y": 560, "sz": 190, "box": "red"}], "ring": {"x": 500, "y": 300, "r": 90}, "arrow": [300, 200, 460, 260]}]
A person is only ever cut out and placed, never repainted."""
import base64, json, urllib.request
from pathlib import Path
import cv2, numpy as np
from .config import CACHE

URL = "https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-general-use.onnx"
FONT = Path(__file__).resolve().parent.parent / "engine" / "fonts"


def cutout(src):
    """The person or object without its background (IS-Net, Apache-2.0)."""
    import onnxruntime as ort
    p = CACHE / "cutout" / "isnet-general-use.onnx"; p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists(): print("[thumb] downloading the cut-out model"); t = p.with_suffix(".part"); urllib.request.urlretrieve(URL, t); t.rename(p)
    n = ort.InferenceSession(str(p), providers=["CPUExecutionProvider"]); im = cv2.imread(str(src)); h, w = im.shape[:2]; k = min(1, 1800 / max(h, w)); im = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA); h, w = im.shape[:2]
    x = cv2.resize(im, (1024, 1024))[:, :, ::-1].astype(np.float32); x = x / max(x.max(), 1) - .5; a = n.run(None, {n.get_inputs()[0].name: x.transpose(2, 0, 1)[None]})[0][0, 0]; a = (a - a.min()) / (a.max() - a.min() + 1e-6)
    a = np.clip((cv2.resize(a, (w, h), interpolation=cv2.INTER_CUBIC) - .2) / .65, 0, 1); q, lab, st, _ = cv2.connectedComponentsWithStats((a > .3).astype(np.uint8)); a[lab != 1 + int(np.argmax(st[1:, 4]))] = 0; ys, xs = np.where(a > .3)
    o = np.dstack([im, (a * 255).astype(np.uint8)])[ys.min():ys.max() + 1, xs.min():xs.max() + 1]; return o


def _crop(src, b):
    im = cv2.imread(str(src)); h, w = im.shape[:2]; s = max(1280 / w, 720 / h) * b.get("z", 1); cw, ch = 1280 / s, 720 / s; x = min(max(b.get("fx", .5) * w - cw / 2, 0), w - cw); y = min(max(b.get("fy", .5) * h - ch / 2, 0), h - ch); im = cv2.resize(im[int(y):int(y + ch), int(x):int(x + cw)], (1280, 720), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
    if b.get("flip"): im = im[:, ::-1]
    f = im.astype(np.float32) / 255; f = np.clip((f - .5) * b.get("con", 1.12) + .5 + b.get("lift", .03), 0, 1); g = f.mean(2, keepdims=True); f = np.clip(g + (f - g) * b.get("sat", 1.25), 0, 1); im = (f * 255).astype(np.uint8); return cv2.addWeighted(im, 1.35, cv2.GaussianBlur(im, (0, 0), 2), -.35, 0)


def _uri(im, ext=".png"): return f"data:image/{ext[1:]};base64," + base64.b64encode(cv2.imencode(ext, im, [1, 94] if ext == ".jpeg" else [])[1]).decode()


def html(t, src):
    b = _uri(_crop(src(t["bg"]["p"]), t["bg"]), ".jpeg"); H = [f'<img src="{b}" style="left:0;top:0;width:1280px;height:720px">']
    if t.get("bg2"):  # a second picture on the right, behind a slanted white line
        x = t.get("split", 640); k = 70; H.append(f'<img src="{_uri(_crop(src(t["bg2"]["p"]), t["bg2"]), ".jpeg")}" style="left:0;top:0;width:1280px;height:720px;clip-path:polygon({x + k}px 0,1280px 0,1280px 720px,{x - k}px 720px)"><svg width="1280" height="720" style="left:0;top:0"><path d="M{x + k} -5 L{x - k} 725" stroke="#fff" stroke-width="14"/></svg>')
    if t.get("shade"): H.append(f'<div style="left:0;top:0;width:1280px;height:720px;background:{t["shade"]}"></div>')
    svg = ""
    if t.get("ring"): r = t["ring"]; svg += f'<ellipse cx="{r["x"]}" cy="{r["y"]}" rx="{r["r"] * r.get("w", 1.1)}" ry="{r["r"]}" transform="rotate(-8 {r["x"]} {r["y"]})" fill="none" stroke="#000" stroke-opacity=".55" stroke-width="24"/><ellipse cx="{r["x"]}" cy="{r["y"]}" rx="{r["r"] * r.get("w", 1.1)}" ry="{r["r"]}" transform="rotate(-8 {r["x"]} {r["y"]})" fill="none" stroke="{r.get("c", "#FFE600")}" stroke-width="15"/>'
    if t.get("arrow"):
        x1, y1, x2, y2 = t["arrow"]; an = np.degrees(np.arctan2(y2 - y1, x2 - x1)); L = np.hypot(x2 - x1, y2 - y1); svg += f'<g transform="translate({x1} {y1}) rotate({an:.1f})"><path d="M0 -20 L{L - 92:.0f} -32 L{L - 104:.0f} -84 L{L:.0f} 0 L{L - 104:.0f} 84 L{L - 92:.0f} 32 L0 20 Z" fill="#FF1E1E" stroke="#fff" stroke-width="7" stroke-linejoin="round" style="filter:drop-shadow(0 6px 10px rgba(0,0,0,.6))"/></g>'
    if t.get("cut"): c = t["cut"]; H.append(f'<img src="{_uri(cutout(src(c["p"])))}" style="left:{c["x"]}px;top:{c["y"]}px;height:{c["h"]}px;filter:contrast(1.08) saturate(1.12) drop-shadow(0 0 5px #fff) drop-shadow(0 0 3px #fff) drop-shadow(0 0 34px rgba(0,0,0,.65))">')
    if svg: H.append(f'<svg width="1280" height="720" style="left:0;top:0">{svg}</svg>')
    for w in t["words"]:
        bx = w.get("box"); st = f'left:{w["x"]}px;top:{w["y"]}px;font-size:{w["sz"]}px;transform:rotate({w.get("rot", 0)}deg);transform-origin:0 50%;'; bg = {"red": "#E8121A", "yellow": "#FFE100", "white": "#fff", "black": "#0a0a0a"}.get(bx)
        H.append(f'<div class="w" style="{st}' + (f'background:{bg};color:{"#0a0a0a" if bx in ("yellow", "white") else "#fff"};padding:.02em .16em .05em;box-shadow:0 10px 30px rgba(0,0,0,.55)' if bx else f'color:{w.get("c", "#fff")};-webkit-text-stroke:{w["sz"] * .09:.0f}px #000;paint-order:stroke fill;filter:drop-shadow(0 8px 12px rgba(0,0,0,.6))') + f'">{w["t"].upper()}</div>')
    f = base64.b64encode((FONT / "anton.woff2").read_bytes()).decode()
    return f'<!doctype html><style>@font-face{{font-family:A;src:url(data:font/woff2;base64,{f})}}*{{margin:0}}body{{width:1280px;height:720px;overflow:hidden;background:#000;position:relative}}body>*{{position:absolute}}.w{{font-family:A;line-height:1.12;letter-spacing:.005em;white-space:nowrap}}</style>' + "".join(H)


def make(ep, ep_dir, work, out, extra=None):
    from playwright.sync_api import sync_playwright; from .real import fetch; import os
    f = Path(ep_dir) / "media.json"; M = {**(json.loads(f.read_text()) if f.exists() else {}), **(extra or {})}; src = lambda i: Path(i) if Path(i).exists() else fetch(dict(M[i], id=i), work); out = Path(out); out.mkdir(parents=True, exist_ok=True); R = []
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=["--no-sandbox", "--force-color-profile=srgb", "--disable-gpu", "--hide-scrollbars"], executable_path=os.getenv("CHROME") or next((c for c in ("/usr/bin/google-chrome", "/usr/bin/google-chrome-stable") if Path(c).exists()), None)); pg = br.new_page(viewport=dict(width=1280, height=720))
        for i, t in enumerate(ep["thumbs"], 1): pg.set_content(html(t, src)); pg.evaluate("document.fonts.ready"); pg.wait_for_timeout(250); p = out / f"thumbnail-{i}.jpg"; pg.screenshot(path=str(p), type="jpeg", quality=93); R.append(p)
        br.close()
    return R


if __name__ == "__main__":  # python -m studio.thumb content/episodes/003-dont-launch   (thumbs.json says what is on each one)
    import sys; from .config import ROOT; ep = Path(sys.argv[1]); w = ROOT / "work" / ep.name; w.mkdir(parents=True, exist_ok=True); print(make({"thumbs": json.loads((ep / "thumbs.json").read_text())}, ep, w, w))
