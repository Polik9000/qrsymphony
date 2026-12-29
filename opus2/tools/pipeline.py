"""One command for the whole experiment loop:

    generate candidate -> minify -> render WAV (from the minified code) -> analyse -> pack URL -> QR bits
    -> (optional) QR encode + decode check -> append a row to experiments/log.csv -> (optional) keep a snapshot

    python tools/pipeline.py src/song.js [--name theme-v3] [--note "what changed"] [--keep] [--qr] [--bpm 125]
                                         [--boot loop|rx|hex] [--aesthetics] [--no-plots]

Nothing is ever overwritten in experiments/kept: every --keep run gets a new numbered directory.
"""
from __future__ import annotations

import argparse
import csv
import datetime
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import analyze  # noqa: E402
import qrsym  # noqa: E402

LOG = ROOT / "experiments" / "log.csv"
FIELDS = ["id", "time", "name", "sha", "src_bytes", "min_bytes", "deflate_bytes", "digits", "url_bytes", "boot",
          "qr_bits", "v40L_used_pct", "v40M_used_pct", "minver_L", "minver_M", "fits_L", "fits_M",
          "duration_s", "lufs", "peak_dbfs", "true_peak", "crest_db", "tilt_db_oct", "stereo_corr", "node_realtime_x",
          "PQ", "CE", "tags", "kept", "note"]


def sh(*cmd) -> str:
    return subprocess.run(list(cmd), check=True, capture_output=True, text=True, cwd=ROOT, encoding="utf-8").stdout


def run(src: Path, name: str, note: str = "", keep: bool = False, qr: bool = False, bpm: float | None = None, boot: str = "loop",
        aesthetics: bool = False, plots: bool = True, iterations: int = 60, ears: bool = False) -> dict:
    work = ROOT / "experiments" / "tmp" / name
    work.mkdir(parents=True, exist_ok=True)
    minjs = work / "min.js"
    b = json.loads(sh("node", "tools/build.mjs", str(src), "--out", str(minjs)))
    code = minjs.read_text(encoding="utf-8")
    packed = qrsym.pack(code, boot, iterations)
    assert qrsym.unpack(packed.url) == code
    (work / "url.txt").write_text(packed.url, encoding="ascii")
    bud = qrsym.budget(packed.url)

    # the WAV is rendered from the JavaScript recovered from the URL itself
    wav = work / "preview.wav"
    r = json.loads(sh("node", "tools/render.mjs", "--url", str(work / "url.txt"), "--out", str(wav), "--replay", "--fast"))
    sc = None
    if 'const CHORDS' in src.read_text(encoding='utf-8') and src.name == 'song.js':
        import score as score_mod
        sc = score_mod.score(str(src), bpm)
        (work / 'score.json').write_text(json.dumps(sc, indent=1), encoding='utf-8')
    m = analyze.analyze(str(wav), bpm, sc)
    (work / "metrics.json").write_text(json.dumps(m, indent=1), encoding="utf-8")
    if plots:
        analyze.plots(str(wav), str(work / "preview"), bpm, f"{name}", (sc or {}).get("sections"))
    row = {"name": name, "sha": hashlib.sha256(code.encode()).hexdigest()[:10], "src_bytes": b["source_bytes"],
           "min_bytes": len(code.encode()), "deflate_bytes": len(packed.raw), "digits": len(packed.digits),
           "url_bytes": len(packed.url), "boot": boot, "qr_bits": bud["bits_needed_v40"],
           "v40L_used_pct": bud["L"]["used_pct"], "v40M_used_pct": bud["M"]["used_pct"],
           "minver_L": bud["L"]["min_version"], "minver_M": bud["M"]["min_version"], "fits_L": bud["L"]["fits"], "fits_M": bud["M"]["fits"],
           "duration_s": m["duration_s"], "lufs": m["lufs_integrated"], "peak_dbfs": max(m["peak_dbfs"]), "true_peak": m["true_peak_dbtp"],
           "crest_db": m["crest_factor_db"], "tilt_db_oct": m["spectral_tilt_db_per_octave"], "stereo_corr": m["stereo_correlation"],
           "node_realtime_x": r["realtimeFactor"], "PQ": "", "CE": "", "tags": "", "kept": "", "note": note}
    if aesthetics:
        import aesthetics as aes
        a = aes.score([str(wav)])[str(wav)]["mean"]
        row["PQ"], row["CE"] = a["PQ"], a["CE"]
        (work / "aesthetics.json").write_text(json.dumps(a), encoding="utf-8")
    if ears:
        import ears as ears_mod
        t = ears_mod.tag(str(wav))
        row["tags"] = "; ".join(f"{l} {v}" for l, v in t["top"][1:6])
        (work / "ears.json").write_text(json.dumps(t, indent=1), encoding="utf-8")
    if qr:
        ecc = "M" if bud["M"]["fits"] else "L"
        if bud[ecc]["fits"]:
            sym = qrsym.encode(packed.url, ecc)
            img = qrsym.to_image(sym.matrix(), 8, 4)
            img.save(work / "qr.png")
            zx = qrsym.decode_zxing(img)
            row["note"] = (note + f" | QR v{sym.version}-{ecc} zxing={'ok' if zx and zx[0]['text'] == packed.url else 'FAIL'}").strip(" |")
        else:
            row["note"] = (note + " | does not fit v40-L").strip(" |")

    LOG.parent.mkdir(exist_ok=True)
    rows = list(csv.DictReader(LOG.open(encoding="utf-8"))) if LOG.exists() else []
    row["id"] = f"{len(rows) + 1:03d}"
    row["time"] = datetime.datetime.now().isoformat(timespec="seconds")
    if keep:
        dest = ROOT / "experiments" / "kept" / f"{row['id']}-{name}"
        dest.mkdir(parents=True, exist_ok=False)
        shutil.copy(src, dest / src.name)
        score_py = ROOT / "src" / "scores" / (src.stem + ".py")
        for extra in (score_py, src.with_suffix(".expect.json"), ROOT / "src" / "engine.js"):
            if extra.exists():
                shutil.copy(extra, dest / extra.name)
        for f in ("min.js", "url.txt", "preview.wav", "metrics.json", "preview.spectrogram.png", "preview.overview.png", "qr.png", "aesthetics.json", "ears.json"):
            if (work / f).exists():
                shutil.copy(work / f, dest / f)
        row["kept"] = dest.name
    with LOG.open("a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, FIELDS)
        if not rows:
            w.writeheader()
        w.writerow(row)
    return {"row": row, "budget": bud, "render": r, "metrics": m}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--name")
    ap.add_argument("--note", default="")
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--qr", action="store_true")
    ap.add_argument("--bpm", type=float, default=None)
    ap.add_argument("--ears", action="store_true")
    ap.add_argument("--boot", default="loop")
    ap.add_argument("--aesthetics", action="store_true")
    ap.add_argument("--no-plots", action="store_true")
    ap.add_argument("--iterations", type=int, default=60)
    a = ap.parse_args()
    src = Path(a.src)
    res = run(src, a.name or src.stem, a.note, a.keep, a.qr, a.bpm, a.boot, a.aesthetics, not a.no_plots, a.iterations, a.ears)
    row = res["row"]
    print(json.dumps({k: row[k] for k in FIELDS if row.get(k) not in ("", None)}, indent=1))
    print("render:", {k: res["render"][k] for k in ("chunks", "maxGapFrames", "overlaps", "peak", "replay")})
