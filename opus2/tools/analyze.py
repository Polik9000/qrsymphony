"""Objective signal analysis of a rendered WAV.  Nothing in here is "listening":
it measures levels, spectrum, timing, pitch content and discontinuities, and draws pictures.

    python tools/analyze.py in.wav [--out prefix] [--bpm 125] [--score score.json] [--title text] [--no-plots]

Writes <prefix>.metrics.json and (unless --no-plots) <prefix>.spectrogram.png / <prefix>.overview.png
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io import wavfile

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
KK_MAJOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
KK_MINOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
BANDS = [("sub_20_60", 20, 60), ("bass_60_250", 60, 250), ("lowmid_250_500", 250, 500), ("mid_500_2k", 500, 2000),
         ("highmid_2k_6k", 2000, 6000), ("high_6k_12k", 6000, 12000), ("air_12k_20k", 12000, 20000)]


def db(x: float) -> float:
    return float(20 * math.log10(max(float(x), 1e-12)))


def load(path: str):
    sr, x = wavfile.read(path)
    if x.dtype == np.int16:
        full = int((np.abs(x.astype(np.int32)) >= 32767).sum())
        x = x.astype(np.float64) / 32768.0
    else:
        x = x.astype(np.float64)
        full = int((np.abs(x) >= 0.9999).sum())
    if x.ndim == 1:
        x = np.stack([x, x], axis=1)
    return sr, x, full


# ----------------------------------------------------------------------------- loudness (ITU-R BS.1770-4)
def k_weight(x: np.ndarray, sr: int) -> np.ndarray:
    # Coefficients derived for arbitrary sample rate (matches the tabulated 48 kHz values).
    f0, G, Q = 1681.974450955533, 3.999843853973347, 0.7071752369554196
    K = math.tan(math.pi * f0 / sr); Vh = 10 ** (G / 20); Vb = Vh ** 0.4996667741545416
    a0 = 1 + K / Q + K * K
    b = [(Vh + Vb * K / Q + K * K) / a0, 2 * (K * K - Vh) / a0, (Vh - Vb * K / Q + K * K) / a0]
    a = [1, 2 * (K * K - 1) / a0, (1 - K / Q + K * K) / a0]
    y = signal.lfilter(b, a, x, axis=0)
    f0, Q = 38.13547087602444, 0.5003270373238773
    K = math.tan(math.pi * f0 / sr); a0 = 1 + K / Q + K * K
    return signal.lfilter([1, -2, 1], [1, 2 * (K * K - 1) / a0, (1 - K / Q + K * K) / a0], y, axis=0)


def block_power(y: np.ndarray, sr: int, win_s: float, hop_s: float) -> np.ndarray:
    win, hop = int(win_s * sr), int(hop_s * sr)
    if len(y) < win:
        return np.array([np.sum(np.mean(y ** 2, axis=0))])
    cs = np.vstack([np.zeros((1, y.shape[1])), np.cumsum(y ** 2, axis=0)])
    idx = np.arange(0, len(y) - win + 1, hop)
    return ((cs[idx + win] - cs[idx]) / win).sum(axis=1)


def lufs_integrated(x: np.ndarray, sr: int) -> float:
    z = block_power(k_weight(x, sr), sr, 0.4, 0.1)
    l = -0.691 + 10 * np.log10(np.maximum(z, 1e-12))
    z = z[l > -70]
    if not len(z):
        return -70.0
    rel = -0.691 + 10 * math.log10(z.mean()) - 10
    z = z[(-0.691 + 10 * np.log10(z)) > rel]
    return float(-0.691 + 10 * math.log10(z.mean())) if len(z) else -70.0


def short_term(x: np.ndarray, sr: int) -> np.ndarray:
    return -0.691 + 10 * np.log10(np.maximum(block_power(k_weight(x, sr), sr, 3.0, 1.0), 1e-12))


# ----------------------------------------------------------------------------- spectrum helpers
def stft_mag(mono: np.ndarray, sr: int, nfft: int = 4096, hop: int = 1024):
    f, t, Z = signal.stft(mono, sr, window="hann", nperseg=nfft, noverlap=nfft - hop, boundary=None, padded=False)
    return f, t, np.abs(Z)


def chroma_from(f: np.ndarray, mag: np.ndarray, fmin: float = 100.0, fmax: float = 4200.0) -> np.ndarray:
    """Pitch-class profile per frame.  Magnitudes are log-compressed and only spectral peaks count, so the
    loud kick/bass and broadband noise do not swamp the harmonic content."""
    sel = (f >= fmin) & (f <= fmax)
    # Suppress overtones: a peak at f that has at least as much energy at f/2 or f/3 is (mostly) the 2nd/3rd
    # harmonic of a lower note.  Without this, sawtooth-rich music reads a fifth too high (3rd harmonics).
    idx = np.arange(len(f), dtype=float)
    half = np.stack([np.interp(idx / 2, idx, mag[:, c]) for c in range(mag.shape[1])], axis=1)
    third = np.stack([np.interp(idx / 3, idx, mag[:, c]) for c in range(mag.shape[1])], axis=1)
    low_ok = (f / 3 >= 60.0)[:, None]
    m = np.maximum(mag - np.maximum(half, third * low_ok), 0)[sel]
    peaks = np.zeros_like(m, dtype=bool)
    peaks[1:-1] = (m[1:-1] > m[:-2]) & (m[1:-1] >= m[2:])
    comp = np.log1p(200 * m / (m.max() + 1e-12)) * peaks
    pc = np.round(69 + 12 * np.log2(f[sel] / 440.0)).astype(int) % 12
    out = np.zeros((12, mag.shape[1]))
    np.add.at(out, pc, comp)
    return out


def best_key(chroma_sum: np.ndarray):
    scores = []
    for tonic in range(12):
        for name, prof in (("major", KK_MAJOR), ("minor", KK_MINOR)):
            scores.append((float(np.corrcoef(np.roll(prof, tonic), chroma_sum)[0, 1]), f"{NOTE_NAMES[tonic]} {name}"))
    scores.sort(reverse=True)
    return scores[:3]


def sethares(freqs: np.ndarray, amps: np.ndarray) -> float:
    """Plomp-Levelt / Sethares sensory dissonance of a set of partials (lower = smoother)."""
    if len(freqs) < 2:
        return 0.0
    i, j = np.triu_indices(len(freqs), 1)
    f1, f2 = np.minimum(freqs[i], freqs[j]), np.maximum(freqs[i], freqs[j])
    s = 0.24 / (0.0207 * f1 + 18.96)
    d = (f2 - f1) * s
    return float(np.sum(np.minimum(amps[i], amps[j]) * (np.exp(-3.51 * d) - np.exp(-5.75 * d))))


def frame_dissonance(f: np.ndarray, col: np.ndarray, npeaks: int = 24) -> float:
    sel = (f > 60) & (f < 6000)
    c = col[sel]; ff = f[sel]
    pk, _ = signal.find_peaks(c)
    if len(pk) < 2:
        return 0.0
    pk = pk[np.argsort(c[pk])[-npeaks:]]
    a = c[pk] / (c[pk].max() + 1e-12)
    return sethares(ff[pk], a) / (a.sum() + 1e-12)


# ----------------------------------------------------------------------------- main analysis
def analyze(path: str, bpm: float | None = None, score: dict | None = None) -> dict:
    sr, x, full_scale = load(path)
    n = len(x)
    mono = x.mean(axis=1)
    m: dict = {"file": Path(path).name, "sample_rate": sr, "channels": 2, "frames": n, "duration_s": round(n / sr, 3)}

    # --- levels
    peak = np.abs(x).max(axis=0)
    up = signal.resample_poly(x, 4, 1, axis=0)
    rms = math.sqrt(float(np.mean(x ** 2)))
    m["peak_dbfs"] = [round(db(p), 2) for p in peak]
    m["true_peak_dbtp"] = round(db(np.abs(up).max()), 2)
    m["full_scale_samples"] = full_scale
    m["rms_dbfs"] = round(db(rms), 2)
    m["crest_factor_db"] = round(db(peak.max()) - db(rms), 2)
    m["lufs_integrated"] = round(lufs_integrated(x, sr), 2)
    st = short_term(x, sr)
    m["lufs_short_term_max"] = round(float(st.max()), 2)
    m["loudness_range_approx_lu"] = round(float(np.percentile(st[st > -50], 95) - np.percentile(st[st > -50], 10)), 2) if (st > -50).any() else 0
    m["dc_offset"] = [round(float(v), 6) for v in x.mean(axis=0)]

    # --- silence / edges (10 ms frames)
    fr = sr // 100
    env = np.sqrt(np.mean(mono[: n // fr * fr].reshape(-1, fr) ** 2, axis=1))
    env_db = 20 * np.log10(np.maximum(env, 1e-9))
    loud = np.where(env_db > -60)[0]
    m["leading_silence_ms"] = int(loud[0] * 10) if len(loud) else None
    m["trailing_silence_ms"] = int((len(env) - 1 - loud[-1]) * 10) if len(loud) else None
    m["last_50ms_peak_dbfs"] = round(db(np.abs(x[-sr // 20:]).max()), 1)
    m["first_sample_abs"] = round(float(np.abs(x[0]).max()), 5)
    quiet = env_db < -50
    longest = cur = 0; where = 0
    for i, q in enumerate(quiet[loud[0]:loud[-1]] if len(loud) else []):
        cur = cur + 1 if q else 0
        if cur > longest:
            longest, where = cur, i
    m["longest_internal_gap_ms"] = longest * 10
    m["longest_internal_gap_at_s"] = round((where + (loud[0] if len(loud) else 0)) / 100 - longest / 100, 2)

    # --- stereo
    L, R = x[:, 0], x[:, 1]
    m["stereo_correlation"] = round(float(np.corrcoef(L, R)[0, 1]), 3) if L.std() > 0 and R.std() > 0 else 1.0
    mid, side = (L + R) / 2, (L - R) / 2
    m["side_to_mid_db"] = round(db(math.sqrt(np.mean(side ** 2)) / (math.sqrt(np.mean(mid ** 2)) + 1e-12)), 2)
    m["mono_folddown_lu"] = round(lufs_integrated(np.stack([mid, mid], 1), sr) - m["lufs_integrated"], 2)
    lo = signal.sosfilt(signal.butter(4, 120, "lowpass", fs=sr, output="sos"), x, axis=0)
    m["bass_below_120hz_correlation"] = round(float(np.corrcoef(lo[:, 0], lo[:, 1])[0, 1]), 3) if lo[:, 0].std() > 1e-9 and lo[:, 1].std() > 1e-9 else 1.0

    # --- discontinuities
    d1 = np.abs(np.diff(x, axis=0)).max(axis=1)
    m["max_sample_jump"] = round(float(d1.max()), 4)
    m["jumps_over_0p25"] = int((d1 > 0.25).sum())
    m["jumps_over_0p5"] = int((d1 > 0.5).sum())

    # --- long-term spectrum
    f, t, mag = stft_mag(mono, sr)
    power = (mag ** 2).mean(axis=1)
    tot = power[(f >= 20) & (f <= 20000)].sum() + 1e-20
    m["band_energy_pct"] = {name: round(100 * float(power[(f >= a) & (f < b)].sum() / tot), 2) for name, a, b in BANDS}
    m["spectral_centroid_hz"] = round(float((f * power).sum() / (power.sum() + 1e-20)), 1)
    edges = 100 * 2 ** (np.arange(0, 20) / 3.0)               # third-octave bands 100 Hz .. 8 kHz
    edges = edges[edges <= 8100]
    lvl = np.array([10 * math.log10(power[(f >= a) & (f < b)].sum() + 1e-20) for a, b in zip(edges[:-1], edges[1:])])
    centers = np.sqrt(edges[:-1] * edges[1:])
    m["spectral_tilt_db_per_octave"] = round(float(np.polyfit(np.log2(centers), lvl, 1)[0]), 2)
    hp = signal.sosfilt(signal.butter(4, 200, "highpass", fs=sr, output="sos"), x, axis=0)
    m["small_speaker_loss_lu"] = round(lufs_integrated(hp, sr) - m["lufs_integrated"], 2)      # what a phone speaker (>200 Hz) keeps
    m["energy_above_16k_pct"] = round(100 * float(power[f >= 16000].sum() / tot), 3)

    # --- pitch content
    f2, t2, mag2 = stft_mag(mono, sr, 8192, 2048)
    chroma = chroma_from(f2, mag2)
    csum = chroma.sum(axis=1)
    m["chroma_pct"] = {NOTE_NAMES[i]: round(100 * float(csum[i] / (csum.sum() + 1e-20)), 1) for i in range(12)}
    m["key_estimates"] = [{"key": k, "r": round(r, 3)} for r, k in best_key(csum)]

    # --- rhythm: tempo from onset-strength autocorrelation
    flux = np.maximum(np.diff(np.log1p(50 * mag), axis=1), 0).sum(axis=0)
    flux = flux - flux.mean()
    ac = signal.correlate(flux, flux, mode="full")[len(flux) - 1:]
    hop_s = 1024 / sr
    lags = np.arange(len(ac)) * hop_s
    sel = (lags > 60 / 200) & (lags < 60 / 60)
    if sel.any() and ac[0] > 0:
        best = lags[sel][np.argmax(ac[sel])]
        m["tempo_estimate_bpm"] = round(60 / best, 1)
        m["beat_periodicity"] = round(float(ac[sel].max() / ac[0]), 3)

    # --- per-bar structure
    if bpm:
        bar = 4 * 60 / bpm
        nb = int(math.ceil(n / sr / bar - 1e-6))
        bars = []
        for b in range(nb):
            seg = x[int(b * bar * sr): int((b + 1) * bar * sr)]
            if not len(seg):
                break
            cols = (t2 >= b * bar) & (t2 < (b + 1) * bar)
            cb = chroma[:, cols].sum(axis=1) if cols.any() else np.zeros(12)
            entry = {"bar": b, "rms_db": round(db(math.sqrt(float(np.mean(seg ** 2)))), 1), "peak_db": round(db(np.abs(seg).max()), 1),
                     "top_pcs": [NOTE_NAMES[i] for i in np.argsort(cb)[::-1][:4]],
                     "dissonance": round(float(np.mean([frame_dissonance(f2, mag2[:, c]) for c in np.where(cols)[0]])) if cols.any() else 0.0, 4)}
            if score and b < len(score.get("bars", [])):
                pcs = score["bars"][b].get("pcs", [])
                scale = score["bars"][b].get("scale", [])
                tot_c = cb.sum() + 1e-20
                entry["chord"] = score["bars"][b].get("name")
                entry["in_chord_pct"] = round(100 * float(cb[pcs].sum() / tot_c), 1) if pcs else None
                entry["in_scale_pct"] = round(100 * float(cb[scale].sum() / tot_c), 1) if scale else None
            bars.append(entry)
        m["bars"] = bars
        sec = []
        for s0 in range(0, nb, 8):                                   # key of every 8-bar section
            cols = (t2 >= s0 * bar) & (t2 < (s0 + 8) * bar)
            if cols.any() and chroma[:, cols].sum() > 0:
                r, k = best_key(chroma[:, cols].sum(axis=1))[0]
                entry = {"section": s0 // 8, "key": k, "r": round(r, 3)}
                if score and s0 // 8 < len(score.get("expected_keys", [])):
                    entry["expected"] = score["expected_keys"][s0 // 8]
                sec.append(entry)
        m["section_keys"] = sec
        m["bar_rms_db_min_max"] = [min(b["rms_db"] for b in bars), max(b["rms_db"] for b in bars)]
        ds = sorted(bars, key=lambda b: -b["dissonance"])[:5]
        m["most_dissonant_bars"] = [(b["bar"], b["dissonance"]) for b in ds]
        m["mean_dissonance"] = round(float(np.mean([b["dissonance"] for b in bars])), 4)
        if score:
            ic = [b["in_chord_pct"] for b in bars if b.get("in_chord_pct") is not None]
            isc = [b["in_scale_pct"] for b in bars if b.get("in_scale_pct") is not None]
            if ic:
                m["mean_in_chord_pct"] = round(float(np.mean(ic)), 1); m["min_in_chord_pct"] = min(ic)
            if isc:
                m["mean_in_scale_pct"] = round(float(np.mean(isc)), 1); m["min_in_scale_pct"] = min(isc)
    return m


def plots(path: str, prefix: str, bpm: float | None, title: str, sections: list | None = None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    sr, x, _ = load(path)
    mono = x.mean(axis=1)
    f, t, mag = stft_mag(mono, sr, 4096, 2048)
    S = 20 * np.log10(mag + 1e-7)
    fig, ax = plt.subplots(3, 1, figsize=(16, 10), gridspec_kw={"height_ratios": [4, 1.2, 1.2]}, constrained_layout=True)
    sel = f >= 30
    ax[0].pcolormesh(t, f[sel], S[sel], shading="auto", cmap="magma", vmin=S.max() - 90, vmax=S.max())
    ax[0].set_yscale("log"); ax[0].set_ylim(30, sr / 2); ax[0].set_ylabel("Hz"); ax[0].set_title(title)
    fr = sr // 20
    k = len(mono) // fr * fr
    env = 20 * np.log10(np.maximum(np.sqrt(np.mean(x[:k].reshape(-1, fr, 2) ** 2, axis=(1, 2))), 1e-6))
    ax[1].plot(np.arange(len(env)) * fr / sr, env, lw=0.8, color="#1f77b4"); ax[1].set_ylim(-60, 0); ax[1].set_ylabel("RMS dBFS (50 ms)")
    step = max(1, len(mono) // 6000)
    ax[2].fill_between(np.arange(0, len(mono), step) / sr, x[::step, 0], -np.abs(x[::step, 1]), lw=0, color="#444")
    ax[2].set_ylim(-1.05, 1.05); ax[2].set_ylabel("L (up) / R (down)"); ax[2].set_xlabel("seconds")
    for a in ax:
        a.set_xlim(0, len(mono) / sr)
        if bpm:
            bar = 240 / bpm
            for b in range(0, int(len(mono) / sr / bar) + 1, 8):
                a.axvline(b * bar, color="w" if a is ax[0] else "#bbb", lw=0.5, alpha=0.6)
        for name, start_bar in (sections or []):
            if bpm:
                ax[0].text(start_bar * 240 / bpm + 0.3, sr / 2 * 0.72, name, color="w", fontsize=9, va="top")
    fig.savefig(prefix + ".spectrogram.png", dpi=80)
    plt.close(fig)

    # long-term spectrum (third-octave) against a pink-noise-like reference slope
    f, t, mag = stft_mag(mono, sr)
    power = (mag ** 2).mean(axis=1)
    edges = 25 * 2 ** (np.arange(0, 31) / 3.0)
    cen = np.sqrt(edges[:-1] * edges[1:])
    lvl = np.array([10 * math.log10(power[(f >= a) & (f < b)].sum() + 1e-20) for a, b in zip(edges[:-1], edges[1:])])
    fig, ax = plt.subplots(figsize=(9, 4), constrained_layout=True)
    ax.semilogx(cen, lvl - lvl.max(), marker="o", ms=3, label="third-octave level")
    ref = -1.5 * np.log2(cen / cen[np.argmax(lvl)])
    ax.semilogx(cen, np.minimum(ref, 0), ls="--", color="gray", label="-1.5 dB/oct per-band reference (~ -4.5 dB/oct density)")
    ax.set_ylim(-60, 3); ax.set_xlim(25, 20000); ax.grid(alpha=0.3, which="both"); ax.legend(); ax.set_xlabel("Hz"); ax.set_ylabel("dB rel. max band")
    ax.set_title(title + " — long-term spectrum")
    fig.savefig(prefix + ".overview.png", dpi=80)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("wav")
    ap.add_argument("--out")
    ap.add_argument("--bpm", type=float)
    ap.add_argument("--score")
    ap.add_argument("--title", default="")
    ap.add_argument("--no-plots", action="store_true")
    a = ap.parse_args()
    prefix = a.out or str(Path(a.wav).with_suffix(""))
    score = json.loads(Path(a.score).read_text(encoding="utf-8")) if a.score else None
    m = analyze(a.wav, a.bpm or (score or {}).get("bpm"), score)
    Path(prefix + ".metrics.json").write_text(json.dumps(m, indent=1), encoding="utf-8")
    if not a.no_plots:
        plots(a.wav, prefix, a.bpm or (score or {}).get("bpm"), a.title or Path(a.wav).name, (score or {}).get("sections"))
    brief = {k: v for k, v in m.items() if k not in ("bars", "chroma_pct")}
    print(json.dumps(brief, indent=1))


if __name__ == "__main__":
    main()
