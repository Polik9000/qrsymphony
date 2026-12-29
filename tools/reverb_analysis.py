"""Objective look at the reverb: simulate the song's 8-line Householder feedback-delay network and
measure its impulse response (decay time per band, echo density, coloration, stereo decorrelation).

    python tools/reverb_analysis.py      -> experiments/reverb.json

This is how the delay-line lengths were chosen: the first design (30-82 ms lines) reached an echo density of only
0.56 after 400 ms (a sparse, fluttery tail); 15-60 ms lines reach 0.90.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from scipy import signal

S = 48000
ROOT = Path(__file__).resolve().parent.parent


def fdn(lengths, g, d, n=S * 4):
    lines = [np.zeros(L) for L in lengths]
    damp = np.zeros(8)
    out = np.zeros((n, 2))
    for i in range(n):
        tap = np.array([lines[j][i % lengths[j]] for j in range(8)])
        s = tap.sum() / 4
        x = 1.0 if i == 0 else 0.0
        damp += d * (tap - s - damp)
        for j in range(8):
            lines[j][i % lengths[j]] = damp[j] * g + x
        out[i, 0] = tap[0::2].sum()
        out[i, 1] = tap[1::2].sum()
    return out


def measure(name, lengths, g, d):
    h = fdn(lengths, g, d)
    m = h.mean(axis=1)

    def rt(y):
        e = np.cumsum(y[::-1] ** 2)[::-1]
        e_db = 10 * np.log10(e / e[0] + 1e-30)
        return round(float(2 * (np.argmax(e_db < -35) - np.argmax(e_db < -5)) / S), 2)

    def band(lo, hi):
        return rt(signal.sosfilt(signal.butter(2, [lo, hi], "bandpass", fs=S, output="sos"), m))

    def density(at):            # share of samples beyond one standard deviation, normalised so that Gaussian noise = 1
        w = m[int(at * S): int(at * S) + 960]
        return round(float((np.abs(w) > w.std()).mean() / 0.3173), 2) if w.std() > 0 else 0.0

    H = np.abs(np.fft.rfft(m[: S * 2]))
    f = np.fft.rfftfreq(S * 2, 1 / S)
    ripple = float((20 * np.log10(H[(f > 200) & (f < 4000)] + 1e-12)).std())
    return {"design": name, "delay_lines_samples": lengths, "feedback": g, "damping": d, "RT60_s": rt(m),
            "RT60_250Hz": band(180, 350), "RT60_1kHz": band(700, 1400), "RT60_4kHz": band(2800, 5600), "RT60_8kHz": band(5600, 11000),
            "echo_density_50ms": density(.05), "echo_density_150ms": density(.15), "echo_density_400ms": density(.4),
            "response_ripple_dB": round(ripple, 1), "LR_correlation": round(float(np.corrcoef(h[:S, 0], h[:S, 1])[0, 1]), 2),
            "first_echo_ms": round(float(np.argmax(np.abs(m) > 1e-9) / S * 1000), 1)}


if __name__ == "__main__":
    rows = [measure("first design: 30-82 ms lines", [1447, 1789, 2137, 2473, 2843, 3181, 3511, 3923], .85, .4),
            measure("FINAL: 15-60 ms lines, feedback .88", [733, 1019, 1361, 1657, 1973, 2281, 2609, 2887], .88, .4)]
    (ROOT / "experiments" / "reverb.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    for r in rows:
        print(r)
