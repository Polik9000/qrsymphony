"""Render each layer of the song on its own (via the QRS_LAYERS debug mask) and tabulate levels per section.

    python tools/stems.py [src/song.js] [--keep]

Used to balance the mix by numbers: RMS / peak of every layer in every section, measured on the
real engine output (effects included).  Stems go to experiments/tmp/stems/.
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from scipy.io import wavfile

ROOT = Path(__file__).resolve().parent.parent
STEMS = {"kick": 1, "clap": 2, "hat": 4, "bass": 8, "pad": 16, "arp": 32, "lead": 64, "bell": 128, "lead+harm": 64 + 256,
         "crash": 512, "build": 1024, "drums": 1 + 2 + 4, "ALL": -1}
BAR = 92160
SECTIONS = ["prelude", "groove", "theme", "theme'", "lift", "break", "finale", "finale'", "coda", "tail"]


def db(x):
    return 20 * math.log10(max(float(x), 1e-9))


def render(name: str, mask: int, src: str, outdir: Path) -> Path:
    out = outdir / f"{name.replace('+', '_')}.wav"
    subprocess.run(["node", str(ROOT / "tools" / "render.mjs"), src, "--layers", str(mask), "--float", str(out), "--quiet"],
                   check=True, cwd=ROOT)
    return out


def main():
    src = next((a for a in sys.argv[1:] if not a.startswith("--")), "src/song.js")
    outdir = ROOT / "experiments" / "tmp" / "stems"
    outdir.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=8) as ex:
        paths = dict(zip(STEMS, ex.map(lambda kv: render(kv[0], kv[1], src, outdir), STEMS.items())))
    rows = {}
    for name, p in paths.items():
        sr, x = wavfile.read(p)
        x = x.astype(np.float64)
        rms, peak = [], []
        for s in range(10):
            seg = x[s * 8 * BAR:(s + 1) * 8 * BAR]
            if not len(seg):
                rms.append(-99); peak.append(-99); continue
            rms.append(db(math.sqrt(np.mean(seg ** 2)))); peak.append(db(np.abs(seg).max()))
        spec = np.abs(np.fft.rfft(x.mean(axis=1)[: 2 ** 22])) ** 2
        f = np.fft.rfftfreq(2 ** 22, 1 / sr)
        cent = float((f * spec).sum() / (spec.sum() + 1e-20))
        rows[name] = {"rms": rms, "peak": peak, "centroid": cent}
    print(f"{'layer':10}" + "".join(f"{s:>9}" for s in SECTIONS) + "   centroid")
    for name, r in rows.items():
        print(f"{name:10}" + "".join(f"{v:9.1f}" if v > -90 else f"{'-':>9}" for v in r["rms"]) + f"   {r['centroid']:7.0f} Hz   (RMS dBFS)")
    print()
    for name, r in rows.items():
        print(f"{name:10}" + "".join(f"{v:9.1f}" if v > -90 else f"{'-':>9}" for v in r["peak"]) + "              (peak dBFS)")
    (outdir / "levels.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
