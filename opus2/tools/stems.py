"""Render every voice of a piece on its own (through the real engine, hall included) and tabulate its level.

    python tools/stems.py build/<name>.js [--json out.json]

Used to balance the mix by numbers: RMS while the voice is actually playing, peak, share of the piece it plays in,
spectral centroid.  Stems go to experiments/tmp/stems/ and are overwritten on the next run.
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
OUT = ROOT / "experiments" / "tmp" / "stems"


def db(x: float) -> float:
    return 20 * math.log10(max(float(x), 1e-9))


def render(js: Path, mask: int, name: str) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    wav = OUT / f"{js.stem}-{name}.wav"
    subprocess.run(["node", str(ROOT / "tools" / "render.mjs"), str(js), "--layers", str(mask), "--fast", "--float", str(wav), "--quiet"],
                   check=True, cwd=ROOT)
    return wav


def measure(wav: Path) -> dict:
    sr, x = wavfile.read(wav)
    x = x.astype(np.float64)
    fr = sr // 20
    n = len(x) // fr * fr
    env = np.sqrt(np.mean(x[:n].reshape(-1, fr, 2) ** 2, axis=(1, 2)))
    active = env > 10 ** (-60 / 20)
    if not active.any():
        return {"rms_active_db": None, "peak_db": None, "active_pct": 0, "centroid_hz": None}
    rms = math.sqrt(float(np.mean(env[active] ** 2)))
    m = x.mean(axis=1)[: 2 ** 21]
    spec = np.abs(np.fft.rfft(m)) ** 2
    f = np.fft.rfftfreq(len(m), 1 / sr)
    return {"rms_active_db": round(db(rms), 1), "peak_db": round(db(np.abs(x).max()), 1), "active_pct": round(100 * float(active.mean()), 1),
            "centroid_hz": round(float((f * spec).sum() / (spec.sum() + 1e-20)))}


def main():
    js = Path(sys.argv[1])
    js = js if js.is_absolute() else Path.cwd() / js
    voices = json.loads(js.with_suffix(".expect.json").read_text(encoding="utf-8"))["voices"]
    jobs = [(v[0], 1 << i) for i, v in enumerate(voices)] + [("ALL", -1)]
    with ThreadPoolExecutor(max_workers=8) as ex:
        wavs = list(ex.map(lambda j: render(js, j[1], j[0]), jobs))
    rows = {}
    print(f"{'voice':6} {'instrument':11} {'level':>5} {'RMS dB (playing)':>17} {'peak dB':>8} {'plays %':>8} {'centroid Hz':>12}")
    for (name, _), wav, v in zip(jobs, wavs, voices + [["ALL", "", 0, 0, 0, "", 0]]):
        r = rows[name] = measure(wav)
        print(f"{name:6} {v[1]:11} {str(v[5]):>5} {str(r['rms_active_db']):>17} {str(r['peak_db']):>8} {r['active_pct']:8.1f} {str(r['centroid_hz']):>12}")
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(rows, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
