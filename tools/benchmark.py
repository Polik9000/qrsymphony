"""Compression / encoding benchmark on the COMPLETE data: URL, measured in QR data bits.

    python tools/benchmark.py <min.js> [--out experiments/benchmarks.md]

For every strategy the complete URL is built (prefix + bootstrap/decoder + payload), the cheapest standard
QR segmentation (numeric / alphanumeric / byte, version 40 length fields) is found by dynamic programming,
and the result is compared with the v40 capacities.  Source size alone is never compared.
"""
from __future__ import annotations

import base64
import json
import math
import subprocess
import sys
import zlib
from pathlib import Path

import brotli

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import qrsym  # noqa: E402

ALNUM = set("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ $%*+-./:")
B43 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ$*+-./:"            # alphanumeric set minus ' ' and '%' (both unsafe in a data: URL)
CAP = {e: qrsym.data_bits(40, e) for e in "LMQH"}


def optimal_bits(data: bytes, version: int = 40) -> int:
    """Minimum QR data bits for a byte string using the best mix of numeric / alphanumeric / byte segments."""
    cc = {"n": 14, "a": 13, "b": 16} if version >= 27 else {"n": 12, "a": 11, "b": 16} if version >= 10 else {"n": 10, "a": 9, "b": 8}
    head = {m: (4 + cc[m]) * 6 for m in cc}
    per = {"n": 20, "a": 33, "b": 48}                           # sixths of a bit per character
    INF = float("inf")
    cur = dict(head)
    up6 = lambda v: v if v == INF else (v + 5) // 6 * 6
    for byte in data:
        ch = chr(byte)
        ok = {"n": 48 <= byte <= 57, "a": byte < 128 and ch in ALNUM, "b": True}
        nxt = {}
        best_prev = min(up6(v) for v in cur.values())
        for m in cur:
            if not ok[m]:
                nxt[m] = INF
                continue
            stay = cur[m] + per[m]
            switch = min((up6(cur[j]) for j in cur if j != m), default=INF) + head[m] + per[m]
            nxt[m] = min(stay, switch)
        cur = nxt
    return int(min(up6(v) for v in cur.values()) // 6)


def min_version(data: bytes, ecc: str) -> int | None:
    for v in range(1, 41):
        if optimal_bits(data, v) <= qrsym.data_bits(v, ecc):
            return v
    return None


def pct_escape(html: str) -> bytes:
    """Minimal escaping for a data:text/html URL body: '%' and '#' must be escaped; non-ASCII as UTF-8 bytes."""
    return html.replace("%", "%25").replace("#", "%23").encode("utf-8")


def digits_of(raw: bytes) -> str:
    return str(int.from_bytes(raw, "big"))


def base43_of(raw: bytes) -> str:
    n = int.from_bytes(b"\x01" + raw, "big")                    # leading 1 keeps leading zero bytes
    out = ""
    while n:
        n, r = divmod(n, 43)
        out = B43[r] + out
    return out


def main():
    src_file = Path(sys.argv[1])
    out_file = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else ROOT / "experiments" / "benchmarks.md"
    js = src_file.read_text(encoding="utf-8")
    data = js.encode("utf-8")
    raw = qrsym.best_deflate(data, 1000)
    br = brotli.compress(data, quality=11, lgwin=16)
    packers = json.loads(subprocess.run(["node", str(ROOT / "tools" / "packers.mjs"), str(src_file)], capture_output=True, text=True, check=True,
                                        cwd=ROOT, encoding="utf-8").stdout)
    html = "<body><script>" + js + "</script>"
    inflate = ".body.pipeThrough(new(DecompressionStream)('deflate-raw'))).text().then(eval)"
    rows = []

    def add(name: str, url: bytes, note: str = "", payload: int | None = None, decoder: int | None = None):
        bits = optimal_bits(url)
        rows.append({"name": name, "url_bytes": len(url), "payload": payload, "decoder": decoder, "bits": bits,
                     "L": round(100 * bits / CAP["L"], 1), "M": round(100 * bits / CAP["M"], 1),
                     "minL": min_version(url, "L"), "minM": min_version(url, "M"), "note": note})

    P = qrsym.PREFIX.encode()
    add("1. plain HTML in the URL (percent-escaped), no compression", P + pct_escape(html), "what a QR 'byte-mode page' normally is", len(pct_escape(html)), 0)
    add("2. Base64 of the HTML (data:text/html;base64,)", b"data:text/html;base64," + base64.b64encode(html.encode("utf-8")), "+33 % for nothing", None, 0)
    boot64 = ("<svg/onload=\"fetch('data:;base64,'+innerHTML).then(r=>new(Response)(r" + inflate + "\">").encode()
    add("3. deflate-raw + Base64 + DecompressionStream", P + boot64 + base64.b64encode(raw), "byte mode: Base64 wastes 2 of every 8 bits", len(base64.b64encode(raw)), len(boot64))
    for k in ("loop", "rx", "hex"):
        head = (qrsym.PREFIX + qrsym.BOOTS[k]).encode()
        add(f"4{'abc'['loop rx hex'.split().index(k)]}. deflate-raw + decimal digits (numeric segment), '{k}' bootstrap", head + digits_of(raw).encode(),
            {"loop": "CHOSEN — Firefox >= 113, also Chrome/Safari", "rx": "same reach, needs even-length hex", "hex": "needs Uint8Array.fromHex (Firefox >= 133)"}[k],
            len(digits_of(raw)), len(head) - len(P))
    boot43 = ("<svg/onload=\"for(n=0n,c of innerHTML)n=n*43n+BigInt('" + B43 + "'.indexOf(c));for(a=[];n>1n;n/=256n)a.unshift(Number(n&255n));"
              "new(Response)(new(Response)(new(Uint8Array)(a))" + inflate + "\">").encode()
    add("5. deflate-raw + base-43 text (alphanumeric segment)", P + boot43 + base43_of(raw).encode(), "decoder alphabet costs more than the denser mode saves", len(base43_of(raw)), len(boot43))
    headbr = (qrsym.PREFIX + qrsym.BOOT_LOOP.replace("'deflate-raw'", "'brotli'")).encode()
    add("6. Brotli + decimal digits", headbr + digits_of(br).encode(), "smallest, but Firefox >= 147 only (Jan 2026); not in Chrome 153 -> rejected", len(digits_of(br)), len(headbr) - len(P))
    lzs = packers["lzstring_uri"]
    add("7. LZ-string (URI-safe alphabet), payload only — its ~1.3 KB decoder NOT counted", P + lzs.encode(), "already worse before adding the decoder", len(lzs), None)
    if "regpack" in packers:
        rp = "<body><script>" + packers["regpack"] + "</script>"
        add("8. RegPack (regex dictionary packer, self-extracting)", P + pct_escape(rp), "text-level packing, byte mode", len(pct_escape(rp)), None)
    if "roadroller" in packers:
        rr = "<body><script>" + packers["roadroller"] + "</script>"
        add("9. Roadroller (context-mixing packer, self-extracting)", P + pct_escape(rr), "strong model, but 6-bit text in byte mode + large decoder", len(pct_escape(rr)), None)

    best = min(r["bits"] for r in rows)
    lines = ["# Compression and encoding benchmark", "",
             f"Input: the final minified player + synth + score, **{len(data)} bytes** of JavaScript (`{src_file.as_posix()}`).",
             f"Raw sizes: zopfli deflate {len(raw)} B, Brotli(q11) {len(br)} B, zlib-9 {len(zlib.compress(data, 9)) - 6} B.", "",
             "Every row is a **complete, working-format URL**; the metric is the number of QR data bits it needs with the best",
             "possible mix of standard segments (numeric 3.33 bits/char, alphanumeric 5.5, byte 8).",
             f"Capacity of one version-40 symbol: L {CAP['L']} bits, M {CAP['M']} bits.", "",
             "| Strategy | URL chars | QR bits | % of v40-L | % of v40-M | min version L / M | Comment |", "|---|---:|---:|---:|---:|:---:|---|"]
    for r in rows:
        fit = lambda v: "does not fit" if v is None else str(v)
        star = " **(smallest)**" if r["bits"] == best else ""
        lines.append(f"| {r['name']} | {r['url_bytes']} | {r['bits']}{star} | {r['L']} | {r['M']} | {fit(r['minL'])} / {fit(r['minM'])} | {r['note']} |")
    out_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out_file.with_suffix(".json")).write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
