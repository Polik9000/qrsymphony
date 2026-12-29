"""Model-based *proxy* for perceived audio quality (Meta "Audiobox Aesthetics").

This is NOT listening.  It is a neural predictor trained on human ratings; it outputs four 1-10 scores:
  PQ production quality, PC production complexity, CE content enjoyment, CU content usefulness.
It is used here only to compare candidates against each other and to catch regressions.

    python tools/aesthetics.py a.wav [b.wav ...] [--window 20]
"""
from __future__ import annotations

import json
import sys
import warnings

import numpy as np
from scipy.io import wavfile

warnings.filterwarnings("ignore")


def load(path: str):
    import torch
    sr, x = wavfile.read(path)
    x = x.astype(np.float32) / (32768.0 if x.dtype == np.int16 else 1.0)
    if x.ndim == 1:
        x = x[:, None]
    return torch.from_numpy(np.ascontiguousarray(x.T)), sr


def score(paths: list[str], window_s: float = 20.0) -> dict:
    from audiobox_aesthetics.infer import initialize_predictor
    predictor = initialize_predictor()
    out = {}
    for p in paths:
        wav, sr = load(p)
        n = wav.shape[1]
        win = int(window_s * sr)
        items = [{"path": wav[:, s:s + win], "sample_rate": sr} for s in range(0, max(1, n - win // 2), win)]
        res = predictor.forward(items)
        keys = ["PQ", "PC", "CE", "CU"]
        mean = {k: round(float(np.mean([r[k] for r in res])), 3) for k in keys}
        out[p] = {"mean": mean, "windows": [{k: round(float(r[k]), 2) for k in keys} for r in res]}
    return out


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    win = float(sys.argv[sys.argv.index("--window") + 1]) if "--window" in sys.argv else 20.0
    if "--window" in sys.argv:
        args.remove(sys.argv[sys.argv.index("--window") + 1])
    r = score(args, win)
    for p, v in r.items():
        print(p, json.dumps(v["mean"]), "| per window PQ:", [w["PQ"] for w in v["windows"]], "CE:", [w["CE"] for w in v["windows"]])
