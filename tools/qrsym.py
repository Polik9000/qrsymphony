"""Core library for the QR Symphony project.

Everything that turns a piece of JavaScript into a QR code (and back) lives here:

    JS source --zopfli--> raw deflate --big-endian int--> decimal digits
    URL = "data:text/html," + bootstrap (byte mode) + digits (numeric mode)
    QR  = one standard symbol with two segments  [byte][numeric]

The only size that matters is the number of *QR data bits* the complete URL needs,
so every helper here reports bits, not just characters.
"""
from __future__ import annotations

import io
import math
import sys
import zlib
from dataclasses import dataclass, field

import numpy as np
import zopfli.zlib as _zopfli_zlib
from PIL import Image
from qrcodegen import QrCode, QrSegment

sys.set_int_max_str_digits(0)        # the payload is one integer with thousands of decimal digits

PREFIX = "data:text/html,"

# Interchangeable bootstraps.  Each one reads the digits that follow the tag (they are the text
# content of the <svg> element, which is never rendered, so no digits flash on screen), turns the
# big integer back into the deflate stream, inflates it with the browser's built-in
# DecompressionStream and evals the resulting JavaScript.  No spaces, '#' or '%' anywhere.
#
# Why <svg onload>: <body onload> is a *window* event handler, so neither the element nor the
# document is on its scope chain ("innerText is not defined").  An <svg> element's own load event
# fires once all of its children are parsed, with the element on the scope chain, so a bare
# `innerHTML` resolves to the digit string.  (Measured in Firefox 155 and Chromium 153.)
#   loop: BigInt + DecompressionStream only                               (Firefox >= 113)
#   rx  : same reach, shorter; needs an even-length hex string (asserted) (Firefox >= 113)
#   hex : shortest; needs Uint8Array.fromHex                              (Firefox >= 133)
_INFLATE = ".body.pipeThrough(new(DecompressionStream)('deflate-raw'))).text().then(eval)"
BOOT_LOOP = ("<svg/onload=for(n=BigInt(innerHTML),a=[];n;n/=256n)a.unshift(Number(n&255n));"
             "new(Response)(new(Response)(new(Uint8Array)(a))" + _INFLATE + ">")
BOOT_RX = ('<svg/onload="new(Response)(new(Response)(new(Uint8Array)('
           "BigInt(innerHTML).toString(16).match(/../g).map(x=>'0x'+x)))" + _INFLATE + '">')
BOOT_HEX = ("<svg/onload=new(Response)(new(Response)(Uint8Array.fromHex(BigInt(innerHTML).toString(16)))"
            + _INFLATE + ">")
BOOTS = {"loop": BOOT_LOOP, "rx": BOOT_RX, "hex": BOOT_HEX}

ECC = {"L": QrCode.Ecc.LOW, "M": QrCode.Ecc.MEDIUM, "Q": QrCode.Ecc.QUARTILE, "H": QrCode.Ecc.HIGH}
ECC_FORMAT_BITS = {1: "L", 0: "M", 3: "Q", 2: "H"}


# ----------------------------------------------------------------------------- compression
def deflate_raw(data: bytes, iterations: int = 200, splitmax: int = 15) -> bytes:
    """Raw DEFLATE (RFC 1951) via zopfli; verified by inflating it again."""
    z = _zopfli_zlib.compress(data, numiterations=iterations, blocksplitting=1, blocksplittingmax=splitmax)
    raw = z[2:-4]                                   # strip zlib header + adler32
    if zlib.decompress(raw, -15) != data:
        raise AssertionError("zopfli output does not inflate back to the input")
    return raw


def best_deflate(data: bytes, iterations: int = 200) -> bytes:
    """Try a few zopfli block-split settings plus plain zlib; keep the shortest valid stream."""
    cands = []
    for splitmax in (1, 2, 3, 15):
        try:
            cands.append(deflate_raw(data, iterations, splitmax))
        except Exception:                           # pragma: no cover - defensive
            pass
    co = zlib.compressobj(9, zlib.DEFLATED, -15, 9)
    cands.append(co.compress(data) + co.flush())
    return min(cands, key=len)


def to_digits(raw: bytes) -> str:
    """Big-endian bytes -> decimal string.  The first deflate byte is never 0 (block header bits),
    so nothing is lost; a little-endian packing would drop trailing 0x00 bytes."""
    if raw[0] == 0:
        raise AssertionError("leading zero byte would be lost in the integer")
    return str(int.from_bytes(raw, "big"))


def from_digits(digits: str) -> bytes:
    n = int(digits)
    return n.to_bytes((n.bit_length() + 7) // 8, "big")


# ----------------------------------------------------------------------------- URL
@dataclass
class Packed:
    js: str
    raw: bytes
    digits: str
    boot: str
    url: str

    @property
    def head(self) -> str:                          # the byte-mode part
        return PREFIX + BOOTS[self.boot]


def pack(js: str, boot: str = "loop", iterations: int = 200) -> Packed:
    data = js.encode("utf-8")
    raw = best_deflate(data, iterations)
    if boot in ("hex", "rx") and raw[0] < 0x10:
        raise AssertionError("first byte < 0x10: hex bootstrap would see an odd-length hex string")
    digits = to_digits(raw)
    assert from_digits(digits) == raw
    url = PREFIX + BOOTS[boot] + digits
    assert url.isascii() and not any(c in url for c in " #%\n\r\t")
    return Packed(js, raw, digits, boot, url)


def unpack(url: str) -> str:
    """Recover the JavaScript from a final URL exactly the way the browser would."""
    assert url.startswith(PREFIX)
    body = url[len(PREFIX):]
    end = body.rindex(">") + 1
    digits = body[end:]
    assert digits.isdigit()
    return zlib.decompress(from_digits(digits), -15).decode("utf-8")


def split_segments(url: str) -> tuple[str, str]:
    """(byte part, trailing digit run)"""
    i = len(url)
    while i and url[i - 1].isdigit():
        i -= 1
    return url[:i], url[i:]


# ----------------------------------------------------------------------------- QR arithmetic
def data_bits(version: int, ecc: str) -> int:
    return QrCode._get_num_data_codewords(version, ECC[ecc]) * 8


def segments_for(url: str, mode: str = "mixed") -> list[QrSegment]:
    if mode == "byte":
        return [QrSegment.make_bytes(url.encode("ascii"))]
    head, digits = split_segments(url)
    segs = [QrSegment.make_bytes(head.encode("ascii"))]
    if digits:
        segs.append(QrSegment.make_numeric(digits))
    return segs


def bits_needed(url: str, version: int = 40, mode: str = "mixed") -> int | None:
    return QrSegment.get_total_bits(segments_for(url, mode), version)


def min_version(url: str, ecc: str, mode: str = "mixed") -> int | None:
    segs = segments_for(url, mode)
    for v in range(1, 41):
        need = QrSegment.get_total_bits(segs, v)
        if need is not None and need <= data_bits(v, ecc):
            return v
    return None


def budget(url: str, mode: str = "mixed") -> dict:
    """How the URL sits in a v40 symbol at each error-correction level."""
    need = bits_needed(url, 40, mode)
    out = {"bits_needed_v40": need, "url_bytes": len(url.encode("utf-8"))}
    for e in "LMQH":
        cap = data_bits(40, e)
        out[e] = {"capacity_bits": cap, "fits": need is not None and need <= cap,
                  "used_pct": None if need is None else round(100 * need / cap, 2),
                  "spare_bits": None if need is None else cap - need,
                  "min_version": min_version(url, e, mode)}
    return out


def max_payload_bytes(boot: str, ecc: str, version: int = 40) -> int:
    """Largest deflate stream (bytes) that still fits behind the given bootstrap."""
    head_bits = 4 + (16 if version >= 10 else 8) + 8 * len(PREFIX + BOOTS[boot])
    avail = data_bits(version, ecc) - head_bits - 4 - (14 if version >= 27 else 12 if version >= 10 else 10)
    d = avail * 3 // 10 + 3
    nb = lambda k: 10 * (k // 3) + (0, 4, 7)[k % 3]
    while nb(d) > avail:
        d -= 1
    return int(d * math.log2(10) // 8)


# ----------------------------------------------------------------------------- QR encode
@dataclass
class Symbol:
    qr: QrCode
    ecc: str
    segments: list = field(default_factory=list)

    @property
    def version(self) -> int:
        return self.qr.get_version()

    @property
    def size(self) -> int:
        return self.qr.get_size()

    def matrix(self) -> np.ndarray:
        n = self.size
        return np.array([[self.qr.get_module(x, y) for x in range(n)] for y in range(n)], dtype=bool)


def encode(url: str, ecc: str = "L", mode: str = "mixed", version: int | None = None) -> Symbol:
    segs = segments_for(url, mode)
    lo, hi = (version, version) if version else (1, 40)
    qr = QrCode.encode_segments(segs, ECC[ecc], lo, hi, -1, False)   # boostecl=False: level is exactly as asked
    return Symbol(qr, ecc, segs)


def to_image(m: np.ndarray, scale: int = 8, border: int = 4) -> Image.Image:
    n = m.shape[0]
    canvas = np.zeros((n + 2 * border, n + 2 * border), dtype=bool)
    canvas[border:border + n, border:border + n] = m
    big = np.kron(canvas, np.ones((scale, scale), dtype=bool))
    return Image.fromarray(np.where(big, 0, 255).astype(np.uint8), "L")


def to_svg(m: np.ndarray, border: int = 4) -> str:
    n = m.shape[0]
    parts = []
    for y in range(n):                              # horizontal runs -> compact path
        x = 0
        while x < n:
            if m[y, x]:
                x0 = x
                while x < n and m[y, x]:
                    x += 1
                parts.append(f"M{x0 + border},{y + border}h{x - x0}v1h-{x - x0}z")
            else:
                x += 1
    dim = n + 2 * border
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {dim} {dim}" width="{dim * 8}" height="{dim * 8}" '
            f'shape-rendering="crispEdges">\n<rect width="100%" height="100%" fill="#fff"/>\n'
            f'<path fill="#000" d="{"".join(parts)}"/>\n</svg>\n')


def read_format_info(m: np.ndarray) -> dict:
    """Read ECC level + mask straight from the symbol's format bits (independent of the encoder object)."""
    bits = 0
    for i in range(0, 6):
        bits |= int(m[i, 8]) << i
    bits |= int(m[7, 8]) << 6
    bits |= int(m[8, 8]) << 7
    bits |= int(m[8, 7]) << 8
    for i in range(9, 15):
        bits |= int(m[8, 14 - i]) << i
    bits ^= 0x5412
    data = bits >> 10
    rem = data
    for _ in range(10):                             # BCH(15,5) check
        rem = (rem << 1) ^ ((rem >> 9) * 0x537)
    ok = ((data << 10) | (rem & 0x3FF)) == bits
    return {"ecc": ECC_FORMAT_BITS[data >> 3], "mask": data & 7, "bch_ok": ok,
            "version": (m.shape[0] - 17) // 4, "modules": m.shape[0]}


# ----------------------------------------------------------------------------- QR decode
def decode_zxing(img: Image.Image) -> list[dict]:
    import zxingcpp
    out = []
    for r in zxingcpp.read_barcodes(img, formats=zxingcpp.BarcodeFormat.QRCode):
        out.append({"text": r.text, "valid": r.valid, "ec_level": r.ec_level, "extra": getattr(r, "extra", None),
                    "symbology_identifier": r.symbology_identifier})
    return out


def decode_opencv(img: Image.Image) -> str:
    import cv2
    arr = np.array(img.convert("L"))
    text, _pts, _straight = cv2.QRCodeDetector().detectAndDecode(arr)
    return text


def png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return buf.getvalue()
