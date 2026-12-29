"""Build the deliverables in output/ from the score and the engine, and collect every measurement they are documented with.

    python tools/release.py build     # url, QR png/svg, wav, html, prototype wavs + all offline verification
    python tools/test_browser.py output/final-url.txt --out experiments/verification --chromium     # real browsers
    python tools/release.py docs      # statistics.txt + README.md from the measured JSON files

Nothing in statistics.txt is typed by hand: every number is read back from a measurement file.
"""
from __future__ import annotations

import csv
import datetime
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import analyze  # noqa: E402
import compose  # noqa: E402
import qr as qrtool  # noqa: E402
import qrsym  # noqa: E402

OUT = ROOT / "output"
VER = ROOT / "experiments" / "verification"
KEPT = ROOT / "experiments" / "kept"
SCORE = ROOT / "src" / "scores" / "allegro.py"
JS = ROOT / "build" / "allegro.js"
BOOT, ECC = "loop", "L"
PY = sys.executable


def sh(*cmd) -> str:
    return subprocess.run(list(map(str, cmd)), check=True, capture_output=True, text=True, cwd=ROOT, encoding="utf-8").stdout


def second_encoder(url: str, mask: int) -> dict:
    """Encode the same two segments with an independent library (segno) and compare the module matrices."""
    import segno
    from PIL import Image
    head, digits = qrsym.split_segments(url)
    qr = segno.make([(head, segno.consts.MODE_BYTE), (digits, segno.consts.MODE_NUMERIC)], error="l", version=40, mask=mask,
                    boost_error=False, micro=False)
    m2 = np.array([[bool(c) for c in row] for row in qr.matrix], dtype=bool)
    m1, _, _ = qrtool.matrix_from_image(Image.open(OUT / "final.png"))
    same = m1.shape == m2.shape and bool(np.array_equal(m1, m2))
    zx = qrsym.decode_zxing(qrsym.to_image(m2, 8, 4))
    return {"library": f"segno {segno.__version__}", "segments": [["byte", len(head)], ["numeric", len(digits)]], "version": 40, "error": "L",
            "mask": mask, "modules": int(m2.shape[0]), "identical_module_matrix_to_final_png": same,
            "differing_modules": int((m1 != m2).sum()) if m1.shape == m2.shape else None,
            "decodes_to_url": bool(zx) and zx[0]["text"] == url}


def build():
    from scipy.io import wavfile
    OUT.mkdir(exist_ok=True); VER.mkdir(parents=True, exist_ok=True)

    # 0. the page source: engine + packed score
    expect = compose.compose(SCORE, JS, quiet=True)
    src = JS.read_text(encoding="utf-8")

    # 1. minify + pack
    minjs = VER / "final.min.js"
    b = json.loads(sh("node", "tools/build.mjs", JS, "--out", minjs))
    code = minjs.read_text(encoding="utf-8")
    packed = qrsym.pack(code, BOOT, iterations=1000)
    assert qrsym.unpack(packed.url) == code
    (OUT / "final-url.txt").write_bytes(packed.url.encode("ascii"))                # exactly the URL, no newline
    url = (OUT / "final-url.txt").read_text(encoding="ascii")
    assert url == packed.url

    # 2. QR code
    info = qrtool.make(url, ECC, str(OUT / "final"), scale=8)
    (OUT / "final.qr.json").replace(VER / "qr-info.json")
    verify = qrtool.verify(url, str(OUT / "final"))
    (VER / "qr-verify.json").write_text(json.dumps(verify, indent=1), encoding="utf-8")
    second = second_encoder(url, info["mask"])
    (VER / "qr-second-encoder.json").write_text(json.dumps(second, indent=1), encoding="utf-8")

    # 3. audio: the WAV is rendered from the JavaScript recovered from the final URL (run exactly as the browser evals it)
    r = json.loads(sh("node", "tools/render.mjs", "--url", OUT / "final-url.txt", "--out", OUT / "final.wav", "--float", VER / "final-from-url.f32.wav", "--replay"))
    (VER / "render-from-url.json").write_text(json.dumps(r, indent=1), encoding="utf-8")

    # 4. readable page; its audio must equal the packed one
    html = ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">\n"
            "<title>QR Opus 2 — readable source</title>\n</head>\n<body>\n"
            "<!--\n  Readable, uncompressed version of the page that the QR code contains.\n"
            "  The QR code holds exactly this script: minified, deflated and written as one decimal number\n"
            "  (see README.md).  Open this file in a browser and press PLAY.\n-->\n<script>\n" + src + "</script>\n</body>\n</html>\n")
    (OUT / "final.html").write_text(html, encoding="utf-8")
    page_js = VER / "final-html-script.js"
    page_js.write_text(html.split("<script>\n", 1)[1].rsplit("</script>", 1)[0], encoding="utf-8")
    sh("node", "tools/render.mjs", page_js, "--float", VER / "final-from-html.f32.wav", "--quiet")
    _, a = wavfile.read(VER / "final-from-url.f32.wav")
    _, c = wavfile.read(VER / "final-from-html.f32.wav")
    same = {"frames_url": int(len(a)), "frames_html": int(len(c)),
            "max_abs_diff": float(np.abs(a.astype(np.float64) - c.astype(np.float64)).max()) if len(a) == len(c) else None,
            "bit_identical": bool(len(a) == len(c) and np.array_equal(a, c))}
    (VER / "html-vs-url.json").write_text(json.dumps(same, indent=1), encoding="utf-8")
    (VER / "final-from-html.f32.wav").unlink()

    # 5. analysis of final.wav
    m = analyze.analyze(str(OUT / "final.wav"), expect["tempo"])
    (VER / "final.metrics.json").write_text(json.dumps(m, indent=1), encoding="utf-8")
    analyze.plots(str(OUT / "final.wav"), str(VER / "final"), expect["tempo"], "QR Opus 2 — final.wav")
    sh(PY, "tools/pitchcheck.py", JS, "--json", VER / "pitchcheck.json")
    sh(PY, "tools/pitchcheck.py", JS, "--isolate", "--json", VER / "pitchcheck-isolated.json")
    sh(PY, "tools/reverb_analysis.py")
    sh(PY, "tools/lint_score.py", JS, "--json", VER / "score-lint.json")
    (VER / "score.json").write_text(json.dumps({k: expect[k] for k in ("title", "tempo", "bar", "bars", "ticks", "keys", "voices", "sections", "packed_chars")}
                                               | {"notes_written": [len(p) for p in expect["written"]]}, indent=1), encoding="utf-8")
    keys()
    import aesthetics
    import ears
    aes = aesthetics.score([str(OUT / "final.wav")])[str(OUT / "final.wav")]
    (VER / "aesthetics-proxy.json").write_text(json.dumps(aes, indent=1), encoding="utf-8")
    (VER / "ears.json").write_text(json.dumps(ears.tag(str(OUT / "final.wav")), indent=1), encoding="utf-8")

    # 6. QR robustness simulation
    robust = qrtool.robust(url, str(OUT / "final"))
    (VER / "qr-robustness.json").write_text(json.dumps(robust, indent=1), encoding="utf-8")

    # 7. the two frozen prototypes
    protos = {}
    for key, pattern in (("classical", "*-proto-A-classical"), ("vocal", "*-proto-B-vocal")):
        d = sorted(KEPT.glob(pattern))[-1]
        shutil.copy(d / "preview.wav", OUT / f"prototype-{key}.wav")
        protos[key] = {"kept": d.name, "sha256": hashlib.sha256((d / "preview.wav").read_bytes()).hexdigest()}

    # 8. what the music itself costs: the same engine with a one-note test score, packed the same way
    import size as size_mod
    import zlib
    engine_only = size_mod.measure(ROOT / "src" / "engine.js", 1000)
    repeats(src, expect["bar"])

    summary = {"built": datetime.datetime.now().isoformat(timespec="seconds"), "source_bytes": len(src.encode("utf-8")),
               "engine_only_deflate_bytes": engine_only["deflate"], "score_cost_deflate_bytes": len(packed.raw) - engine_only["deflate"],
               "engine_bytes": len((ROOT / "src" / "engine.js").read_bytes()), "score_bytes": len(SCORE.read_bytes()),
               "minified_bytes": len(code.encode("utf-8")), "deflate_bytes": len(packed.raw), "digits": len(packed.digits), "bootstrap": BOOT,
               "head_bytes": len(packed.head), "url_bytes": len(url.encode("utf-8")), "url_sha256": hashlib.sha256(url.encode()).hexdigest(),
               "payload_budget_bytes": qrsym.max_payload_bytes(BOOT, ECC), "minifier": b, "budget": qrsym.budget(url), "qr": info, "prototypes": protos,
               "render": {k: r[k] for k in ("rate", "contextRate", "frames", "duration", "chunks", "maxGapFrames", "overlaps", "peak", "replay", "ui", "title", "realtimeFactor")}}
    (VER / "build.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    pitch = json.loads((VER / "pitchcheck.json").read_text(encoding="utf-8"))
    lint = json.loads((VER / "score-lint.json").read_text(encoding="utf-8"))
    print(json.dumps({k: summary[k] for k in ("source_bytes", "minified_bytes", "deflate_bytes", "payload_budget_bytes", "digits", "url_bytes")}, indent=1))
    print("QR:", info["version"], info["ecc"], info["used_pct"], "% |", {k: v["identical_to_url"] for k, v in verify["decoders"].items()}, "| svg:", verify["svg"],
          "| second encoder identical:", second["identical_module_matrix_to_final_png"])
    print("html vs url:", same)
    print("audio:", {k: m[k] for k in ("duration_s", "peak_dbfs", "true_peak_dbtp", "lufs_integrated", "full_scale_samples", "leading_silence_ms", "trailing_silence_ms")})
    print("pitch:", pitch["roundtrip"]["ok"], pitch["summary"], "| lint parallels:", len(lint["parallels"]))
    print("proxy:", aes["mean"])


def repeats(src: str, bar: int = 16):
    """How repetitive is the packed score text?  Per part: deflated alone, and its longest literal repeat (with bars)."""
    import zlib
    durations = [1, 2, 3, 4, 6, 8, 12, 16]
    packed_parts = json.loads("[" + src.split("const PARTS = [", 1)[1].split("];", 1)[0] + "]")

    def bar_of(text: str, pos: int) -> int:
        """Bar in which the character at pos is read: walk the text like the page's decoder (notes and rests advance time)."""
        t, key_arg = 0, False
        for ch in text[:pos]:
            v = ord(ch) - 33
            if key_arg:
                key_arg = False                        # the character after a key change names the new key
            elif v == 86:
                key_arg = True
            elif v < 72:
                t += durations[v // 9]
            elif v < 80:
                t += durations[v - 72]
        return t // bar + 1

    rep = []
    for p, text in enumerate(packed_parts):
        longest, where = 0, None
        for L in range(len(text) // 2, 3, -1):
            seen = {}
            for k in range(len(text) - L + 1):
                s = text[k:k + L]
                if s in seen and k >= seen[s] + L:
                    longest, where = L, (seen[s], k)
                    break
                seen.setdefault(s, k)
            if longest:
                break
        rep.append({"part": p, "chars": len(text), "deflated_alone": len(zlib.compress(text.encode(), 9)) - 6, "longest_literal_repeat": longest,
                    "first_at_bar": bar_of(text, where[0]) if where else None, "again_at_bar": bar_of(text, where[1]) if where else None})
    (VER / "score-repeats.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    print("repeats:", rep)


FORM = [  # (first bar, last bar, section, key the score is in)
    (1, 8, "first theme", "G major"), (9, 14, "transition (modulates)", "G major -> D major"), (15, 28, "second theme + closing group", "D major"),
    (29, 32, "development: theme in minor", "D minor"), (33, 37, "development: sequence", "A minor -> G major"),
    (38, 42, "development: dominant pedal", "G major (on its dominant)"), (43, 50, "recapitulation: first theme", "G major"),
    (51, 66, "recapitulation: second theme + closing", "G major"), (67, 73, "coda", "G major")]


def tick_positions(score: dict, rate: int = 48000) -> list[float]:
    """Sample position of every sixteenth, replicating the engine's tempo map (ritardando at section ends)."""
    pos, out, start = 0.0, [], 0
    for bars, _who, _d0, _d1, rit in score["sections"]:
        end = start + 16 * bars
        for t in range(start, end):
            out.append(pos)
            slow = 1 + rit * .07 * max(0, (t - end + 9) / 8) ** 2
            pos += rate * 15 / score["tempo"] * slow
        start = end
    out.append(pos)
    return out


def keys():
    """Key estimate (Krumhansl-Kessler profiles on the chroma of final.wav) for each formal section."""
    from scipy.io import wavfile
    sc = json.loads((VER / "score.json").read_text(encoding="utf-8"))
    sr, x = wavfile.read(OUT / "final.wav")
    mono = x.astype(np.float64).mean(axis=1) / 32768
    f, t, mag = analyze.stft_mag(mono, sr, 8192, 2048)
    chroma = analyze.chroma_from(f, mag)
    ticks = tick_positions(sc, sr)
    # the notes the page actually played (all voices, continuo included), from the engine's own note log
    sh("node", "tools/render.mjs", JS, "--fast", "--notes", VER / "notes-played.json", "--quiet")
    played = json.loads((VER / "notes-played.json").read_text(encoding="utf-8"))["sounded"]
    (VER / "notes-played.json").unlink()
    rows = []
    for a, b, name, expected in FORM:
        t0, t1 = ticks[(a - 1) * 16] / sr, ticks[b * 16] / sr
        cols = (t >= t0) & (t < t1)
        est = analyze.best_key(chroma[:, cols].sum(axis=1))
        hist = np.zeros(12)                        # pitch classes of the played notes, weighted by length and loudness
        for v, tick, length, pitch, touch, begin, flags, samples in played:
            if (a - 1) * 16 <= tick < b * 16:
                hist[pitch % 12] += length * (0.5 if flags & 2 else 1) * touch
        sym = analyze.best_key(hist)
        rows.append({"bars": f"{a}-{b}", "section": name, "score": expected, "seconds": [round(t0, 2), round(t1, 2)],
                     "from_audio": [{"key": k, "r": round(r, 3)} for r, k in est], "from_played_notes": [{"key": k, "r": round(r, 3)} for r, k in sym]})
        print(f"bars {a:2d}-{b:2d}  {name:40} score: {expected:26} audio: " + ", ".join(f"{k} ({r:.2f})" for r, k in est[:2])
              + "  |  notes: " + ", ".join(f"{k} ({r:.2f})" for r, k in sym[:2]))
    (VER / "section-keys.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")


if __name__ == "__main__":
    {"build": build, "keys": keys, "repeats": lambda: repeats(JS.read_text(encoding="utf-8")),
     "docs": lambda: __import__("release_docs").docs()}[sys.argv[1]]()
