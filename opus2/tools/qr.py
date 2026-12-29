"""QR code generation, verification and scan-robustness simulation for the final URL.

    python tools/qr.py make   <url.txt> --ecc L --prefix output/final [--scale 8] [--version 40]
    python tools/qr.py verify <url.txt> --prefix output/final
    python tools/qr.py robust <url.txt> --prefix output/final

make    encodes the URL as two standard segments [byte][numeric] in ONE symbol (no Structured Append),
        with exactly the requested error-correction level, and writes <prefix>.png and <prefix>.svg.
verify  decodes the PNG with four decoders (zxing-cpp, OpenCV, jsQR, zxing-wasm) and the rasterised SVG,
        compares byte-for-byte with the URL, and reads version / ECC level / mask from the image itself.
robust  re-decodes the symbol after simulated camera degradations and reports where decoding stops working.
"""
from __future__ import annotations

import argparse
import io
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import qrsym  # noqa: E402

MODE_NAMES = {0x1: "numeric", 0x2: "alphanumeric", 0x4: "byte", 0x8: "kanji"}


def make(url: str, ecc: str, prefix: str, scale: int = 8, version: int | None = None, border: int = 4) -> dict:
    sym = qrsym.encode(url, ecc, "mixed", version)
    m = sym.matrix()
    img = qrsym.to_image(m, scale, border)
    img.save(prefix + ".png", optimize=True)
    Path(prefix + ".svg").write_text(qrsym.to_svg(m, border), encoding="utf-8")
    need = qrsym.bits_needed(url, sym.version)
    cap = qrsym.data_bits(sym.version, ecc)
    fmt = qrsym.read_format_info(m)
    info = {"version": sym.version, "modules": sym.size, "ecc": ecc, "mask": sym.qr.get_mask(), "format_info_from_matrix": fmt,
            "segments": [{"mode": MODE_NAMES[s.get_mode()._modebits], "characters": s.get_num_chars(), "data_bits": len(s._bitdata),
                          "header_bits": 4 + s.get_mode().num_char_count_bits(sym.version)} for s in sym.segments],
            "bits_used": need, "capacity_bits": cap, "capacity_codewords": cap // 8, "used_pct": round(100 * need / cap, 2), "spare_bits": cap - need,
            "url_bytes": len(url.encode("utf-8")), "png": {"pixels": img.size[0], "scale_px_per_module": scale, "quiet_zone_modules": border},
            "structured_append": False, "eci": False}
    Path(prefix + ".qr.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    return info


def matrix_from_image(img: Image.Image) -> np.ndarray:
    """Recover the module matrix from the picture alone (bounding box of dark pixels / finder pattern geometry)."""
    a = np.array(img.convert("L")) < 128
    ys, xs = np.where(a)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    run = 0
    while a[y0, x0 + run]:
        run += 1                                   # top-left finder: first dark run is 7 modules wide
    mod = run / 7
    n = int(round((x1 - x0) / mod))
    centers = (np.arange(n) + 0.5) * mod
    return a[np.ix_((y0 + centers).astype(int), (x0 + centers).astype(int))], mod, (x0, y0)


def decode_all(img: Image.Image, tmp: Path) -> dict:
    out = {}
    zx = qrsym.decode_zxing(img)
    out["zxing-cpp"] = {"text": zx[0]["text"] if zx else None, "ec_level": zx[0]["ec_level"] if zx else None, "extra": zx[0]["extra"] if zx else None}
    try:
        out["opencv"] = {"text": qrsym.decode_opencv(img) or None}
    except Exception as e:                           # pragma: no cover
        out["opencv"] = {"text": None, "error": str(e)[:100]}
    img.save(tmp)
    try:
        js = json.loads(subprocess.run(["node", str(ROOT / "tools" / "decode_js.mjs"), str(tmp)], capture_output=True, text=True, check=True, cwd=ROOT, encoding="utf-8").stdout)
        out["jsqr"] = js.get("jsqr", {})
        out["zxing-wasm"] = js.get("zxing_wasm", {})
    except Exception as e:                           # pragma: no cover
        out["jsqr"] = {"text": None, "error": str(e)[:200]}
    return out


def verify(url: str, prefix: str) -> dict:
    tmp = ROOT / "experiments" / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    img = Image.open(prefix + ".png")
    res: dict = {"png_size": img.size, "png_mode": img.mode}
    m, mod, origin = matrix_from_image(img)
    res["from_image"] = {**qrsym.read_format_info(m), "module_px": round(float(mod), 3), "quiet_zone_px": [int(origin[0]), int(origin[1])],
                         "quiet_zone_modules": round(origin[0] / mod, 2)}
    dec = decode_all(img, tmp / "verify.png")
    res["decoders"] = {k: {"decoded": v.get("text") is not None, "identical_to_url": v.get("text") == url,
                           **({"ec_level": v["ec_level"]} if v.get("ec_level") else {}), **({"extra": str(v["extra"])} if v.get("extra") else {}),
                           **({"version": v["version"]} if v.get("version") else {}), **({"chunks": v["chunks"]} if v.get("chunks") else {}),
                           **({"error": v["error"]} if v.get("error") else {})} for k, v in dec.items()}
    # the SVG, rasterised by a browser engine
    try:
        from playwright.sync_api import sync_playwright
        svg = Path(prefix + ".svg").read_text(encoding="utf-8")
        with sync_playwright() as pw:
            br = pw.chromium.launch(headless=True)
            page = br.new_page(viewport={"width": 1600, "height": 1600})
            page.set_content(f"<body style='margin:0;background:#fff'>{svg}</body>")
            shot = page.locator("svg").screenshot()
            br.close()
        simg = Image.open(io.BytesIO(shot)).convert("L")
        zx = qrsym.decode_zxing(simg)
        res["svg"] = {"rasterised_px": simg.size, "decoded": bool(zx), "identical_to_url": bool(zx) and zx[0]["text"] == url}
        sm, _, _ = matrix_from_image(simg)
        res["svg"]["same_modules_as_png"] = bool(sm.shape == m.shape and np.array_equal(sm, m))
    except Exception as e:                           # pragma: no cover
        res["svg"] = {"error": str(e)[:200]}
    res["all_identical"] = all(v["identical_to_url"] for k, v in res["decoders"].items() if k in ("zxing-cpp",)) and res.get("svg", {}).get("identical_to_url", False)
    return res


# ----------------------------------------------------------------------------- degradations
def rescale(img: Image.Image, px_per_module: float, modules: int) -> Image.Image:
    size = int(round(px_per_module * modules))
    return img.resize((size, size), Image.LANCZOS if px_per_module < 8 else Image.NEAREST)


def perspective(img: Image.Image, tilt: float) -> Image.Image:
    import cv2
    a = np.array(img)
    h, w = a.shape[:2]
    d = tilt * w
    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    dst = np.float32([[d, d * 0.6], [w - d * 0.3, 0], [w, h], [0, h - d * 0.4]])
    M = cv2.getPerspectiveTransform(src, dst)
    return Image.fromarray(cv2.warpPerspective(a, M, (w, h), flags=cv2.INTER_LINEAR, borderValue=255))


def degrade(img: Image.Image, *, px: float | None = None, blur: float = 0, noise: float = 0, jpeg: int | None = None, rotate: float = 0,
            tilt: float = 0, contrast: tuple[int, int] | None = None, damage: float = 0, seed: int = 1, modules: int = 185) -> Image.Image:
    rng = np.random.default_rng(seed)
    out = img.convert("L")
    if damage:                                           # flip a random fraction of the data modules (dirt / glare / dead pixels)
        a = np.array(out)
        mod = a.shape[0] // modules
        flip = rng.random((modules, modules)) < damage
        flip[:4], flip[-4:], flip[:, :4], flip[:, -4:] = False, False, False, False
        flip[4:13, 4:13] = flip[4:13, -13:-4] = flip[-13:-4, 4:13] = False      # leave the finder patterns alone
        big = np.kron(flip, np.ones((mod, mod), dtype=bool))
        a[: big.shape[0], : big.shape[1]][big] = 255 - a[: big.shape[0], : big.shape[1]][big]
        out = Image.fromarray(a)
    if px:
        out = rescale(out, px, modules)
    if rotate:
        out = out.rotate(rotate, resample=Image.BICUBIC, expand=True, fillcolor=255)
    if tilt:
        out = perspective(out, tilt)
    if blur:
        out = out.filter(ImageFilter.GaussianBlur(blur))
    if contrast:
        lo, hi = contrast
        out = Image.fromarray((lo + (np.array(out).astype(np.float32) / 255) * (hi - lo)).astype(np.uint8))
    if noise:
        a = np.array(out).astype(np.float32) + rng.normal(0, noise, (out.size[1], out.size[0]))
        out = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    if jpeg:
        buf = io.BytesIO(); out.save(buf, "JPEG", quality=jpeg); out = Image.open(io.BytesIO(buf.getvalue())).convert("L")
    return out


def robust(url: str, prefix: str) -> dict:
    img = Image.open(prefix + ".png").convert("L")
    modules = img.size[0] // 8 if img.size[0] % 8 == 0 else 185
    ok = lambda im: (lambda z: bool(z) and z[0]["text"] == url)(qrsym.decode_zxing(im))
    tests = {
        "module size (px)": [("%.1f" % p, dict(px=p)) for p in (6, 4, 3, 2.5, 2, 1.7, 1.5)],
        "gaussian blur sigma at 4 px/module": [("%.1f" % b, dict(px=4, blur=b)) for b in (0.6, 1.0, 1.4, 1.8, 2.2)],
        "sensor noise sigma (of 255) at 4 px/module": [(str(n), dict(px=4, noise=n)) for n in (10, 25, 40, 60, 80)],
        "JPEG quality at 4 px/module": [(str(q), dict(px=4, jpeg=q)) for q in (70, 40, 20, 10, 5)],
        "rotation (degrees) at 4 px/module": [(str(r), dict(px=4, rotate=r)) for r in (2, 7, 15, 30, 45)],
        "perspective tilt (fraction of width) at 4 px/module": [("%.2f" % t, dict(px=4, tilt=t)) for t in (0.03, 0.06, 0.1, 0.15)],
        "low contrast (black..white levels) at 4 px/module": [(f"{a}-{b}", dict(px=4, contrast=(a, b))) for a, b in ((40, 215), (80, 175), (100, 155), (115, 140))],
        "randomly flipped modules (%)": [("%.1f" % (100 * d), dict(damage=d)) for d in (0.002, 0.004, 0.006, 0.008, 0.012, 0.02)],
        "phone-photo mix (px/module, blur, noise, JPEG, tilt)": [
            ("4.0/0.7/8/70/0.03", dict(px=4, blur=0.7, noise=8, jpeg=70, tilt=0.03)),
            ("3.0/0.7/8/60/0.03", dict(px=3, blur=0.7, noise=8, jpeg=60, tilt=0.03)),
            ("3.0/1.0/12/50/0.05", dict(px=3, blur=1.0, noise=12, jpeg=50, tilt=0.05)),
            ("2.5/1.0/12/50/0.05", dict(px=2.5, blur=1.0, noise=12, jpeg=50, tilt=0.05)),
        ],
    }
    out = {}
    for name, cases in tests.items():
        row = {}
        for label, kw in cases:
            wins = sum(ok(degrade(img, modules=modules, seed=s, **kw)) for s in (1, 2, 3))
            row[label] = f"{wins}/3"
        out[name] = row
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["make", "verify", "robust"])
    ap.add_argument("url")
    ap.add_argument("--ecc", default="L")
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--scale", type=int, default=8)
    ap.add_argument("--version", type=int)
    a = ap.parse_args()
    url = Path(a.url).read_text(encoding="ascii").strip()
    if a.cmd == "make":
        r = make(url, a.ecc, a.prefix, a.scale, a.version)
    elif a.cmd == "verify":
        r = verify(url, a.prefix)
        Path(a.prefix + ".verify.json").write_text(json.dumps(r, indent=1), encoding="utf-8")
    else:
        r = robust(url, a.prefix)
        Path(a.prefix + ".robust.json").write_text(json.dumps(r, indent=1), encoding="utf-8")
    print(json.dumps(r, indent=1))


if __name__ == "__main__":
    main()
