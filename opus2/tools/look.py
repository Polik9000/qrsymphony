"""Look at a stretch of audio: a zoomed spectrogram and level figures (a substitute for listening while developing).

    python tools/look.py in.wav --out prefix [--start 0] [--end 10] [--fmax 6000] [--windows 2.0]

Writes <prefix>.png and prints RMS / peak / spectral centroid per window of the given length (seconds).
"""
from __future__ import annotations

import argparse
import math

import numpy as np
from scipy import signal
from scipy.io import wavfile


def db(x: float) -> float:
    return 20 * math.log10(max(float(x), 1e-9))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("wav")
    ap.add_argument("--out", required=True)
    ap.add_argument("--start", type=float, default=0)
    ap.add_argument("--end", type=float, default=None)
    ap.add_argument("--fmax", type=float, default=6000)
    ap.add_argument("--windows", type=float, default=2.0)
    ap.add_argument("--nfft", type=int, default=4096)
    a = ap.parse_args()
    sr, x = wavfile.read(a.wav)
    x = x.astype(np.float64) / (32768.0 if x.dtype == np.int16 else 1.0)
    if x.ndim == 1:
        x = np.stack([x, x], 1)
    end = a.end or len(x) / sr
    seg = x[int(a.start * sr): int(end * sr)]
    mono = seg.mean(axis=1)

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    f, t, Z = signal.stft(mono, sr, window="hann", nperseg=a.nfft, noverlap=a.nfft - a.nfft // 8, boundary=None, padded=False)
    S = 20 * np.log10(np.abs(Z) + 1e-7)
    sel = f <= a.fmax
    fig, ax = plt.subplots(2, 1, figsize=(16, 9), gridspec_kw={"height_ratios": [4, 1]}, constrained_layout=True)
    ax[0].pcolormesh(t + a.start, f[sel], S[sel], shading="auto", cmap="magma", vmin=S.max() - 80, vmax=S.max())
    ax[0].set_ylabel("Hz"); ax[0].set_title(f"{a.wav}  {a.start:.1f}-{end:.1f} s")
    fr = sr // 100
    k = len(mono) // fr * fr
    env = 20 * np.log10(np.maximum(np.sqrt(np.mean(seg[:k].reshape(-1, fr, 2) ** 2, axis=(1, 2))), 1e-6))
    ax[1].plot(np.arange(len(env)) * fr / sr + a.start, env, lw=0.8); ax[1].set_ylim(-70, 0); ax[1].set_ylabel("RMS dBFS (10 ms)")
    for q in ax:
        q.set_xlim(a.start, end)
    fig.savefig(a.out + ".png", dpi=70)
    plt.close(fig)

    w = int(a.windows * sr)
    print(f"{'t (s)':>8} {'rms dB':>7} {'peak dB':>8} {'centroid Hz':>12} {'L/R corr':>9}")
    for s in range(0, len(seg) - w // 2, w):
        c = seg[s:s + w]
        m = c.mean(axis=1)
        sp = np.abs(np.fft.rfft(m * np.hanning(len(m)))) ** 2
        ff = np.fft.rfftfreq(len(m), 1 / sr)
        cen = float((ff * sp).sum() / (sp.sum() + 1e-20))
        corr = float(np.corrcoef(c[:, 0], c[:, 1])[0, 1]) if c[:, 0].std() > 0 and c[:, 1].std() > 0 else 1.0
        print(f"{a.start + s / sr:8.1f} {db(np.sqrt(np.mean(c ** 2))):7.1f} {db(np.abs(c).max()):8.1f} {cen:12.0f} {corr:9.2f}")


if __name__ == "__main__":
    main()
