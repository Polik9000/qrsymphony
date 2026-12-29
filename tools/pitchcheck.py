"""End-to-end pitch verification: is every melody note the engine plays the note the score says?

An independent Python decoder turns the tune strings of the source into (time, expected frequency) lists using
the *specification* (scale degrees of D minor, raised 7th / raised 3rd bars, +2 semitones from section 6).
The lead and bell layers are then rendered alone with the real engine and the fundamental of every note is
measured by autocorrelation.  Reports the deviation in cents.

    python tools/pitchcheck.py [src/song.js]
"""
from __future__ import annotations

import json
import math
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.io import wavfile

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import score as score_mod  # noqa: E402

S, T = 48000, 5760
SCALE = [0, 2, 3, 5, 7, 8, 10]


def js_string_table(src: str, name: str) -> list[str | None]:
    """Evaluate `const NAME = [ ... ];` where entries are concatenations of string literals / named constants."""
    consts = {}
    for decl in re.finditer(r"const ((?:\w+ = [^;]+?)(?:, \w+ = [^;]+?)*);", src):
        for part in re.split(r",\s*(?=\w+ = )", decl.group(1)):
            k, v = part.split(" = ", 1)
            consts[k.strip()] = v.strip()

    def ev(expr: str) -> str:
        out = ""
        for term in [t.strip() for t in expr.split("+")]:
            if term.startswith("'"):
                out += term.strip("'")
            elif term in consts:
                out += ev(consts[term])
            else:
                raise ValueError(f"cannot evaluate {term!r}")
        return out

    body = re.search(rf"const {name} = \[(.*?)\n\];", src, re.S).group(1)
    body = "\n".join(line.split("//")[0] for line in body.splitlines())
    entries, cur, depth = [], "", 0
    for ch in body:
        if ch == "," and depth == 0:
            entries.append(cur.strip()); cur = ""
        else:
            cur += ch
    entries.append(cur.strip())
    while entries and entries[-1] == "":
        entries.pop()
    return [ev(e) if e else None for e in entries]


def expected_notes(src_path: str, table: str) -> list[dict]:
    src = Path(src_path).read_text(encoding="utf-8")
    chords = score_mod.chords_from_source(src)
    notes = []
    for section, tune in enumerate(js_string_table(src, table)):
        if not tune:
            continue
        at = section * 128
        for k in range(0, len(tune), 2):
            d, n = ord(tune[k]) - 76, int(tune[k + 1], 36)
            if d >= 0:
                bar = at // 16
                c = ord(chords[min(bar, 71)])
                alt = 6 if c > 96 else 2 if c > 64 else 9
                key = 2 if section > 5 else 0
                semis = 12 * (d // 7) + SCALE[d % 7] + (1 if d % 7 == alt else 0) + key
                notes.append({"step": at, "len": n, "degree": d, "hz": 36.708 * 2 ** (semis / 12), "section": section, "bar": bar})
            at += n
    return notes


def f0(x: np.ndarray, sr: int, guess: float) -> float:
    """Autocorrelation pitch near an expected value (searching +-4 semitones)."""
    x = x - x.mean()
    if np.abs(x).max() < 1e-4:
        return 0.0
    n = len(x)
    spec = np.fft.rfft(x * np.hanning(n), 4 * n)
    ac = np.fft.irfft(np.abs(spec) ** 2)
    lo, hi = int(sr / (guess * 1.26)), int(sr / (guess / 1.26)) + 2
    seg = ac[lo:hi]
    k = int(np.argmax(seg)) + lo
    a, b, c = ac[k - 1], ac[k], ac[k + 1]
    k += 0.5 * (a - c) / (a - 2 * b + c + 1e-20)
    return sr / k


def check(src: str, table: str, mask: int, label: str) -> dict:
    (ROOT / "experiments" / "tmp").mkdir(parents=True, exist_ok=True)
    out = ROOT / "experiments" / "tmp" / f"pitch-{label}.wav"
    # Measure the dry voice: echoes of earlier notes land exactly on later onsets (dotted-eighth delay) and would
    # be mistaken for the note itself.  Only the two output lines are changed; all pitch logic is untouched.
    code = Path(src).read_text(encoding="utf-8")
    dry = code.replace("+ echoOutL + wetL * .2", "").replace("+ echoOutR + wetR * .2", "")
    assert dry != code and "echoOutL + wetL" not in dry
    tmp = ROOT / "experiments" / "tmp" / "pitch-dry.js"
    tmp.write_text(dry, encoding="utf-8")
    subprocess.run(["node", str(ROOT / "tools" / "render.mjs"), str(tmp), "--layers", str(mask), "--float", str(out), "--quiet"], check=True, cwd=ROOT)
    sr, x = wavfile.read(out)
    mono = x.astype(np.float64).mean(axis=1)
    notes = expected_notes(src, table)
    errs, worst = [], []
    for nt in notes:
        if nt["step"] >= 1120:                      # ritardando zone: timing no longer on the fixed grid
            continue
        a = int((nt["step"] + nt["len"] * 0.35) * T)
        b = int((nt["step"] + nt["len"] * 0.95) * T)
        b = min(b, a + 9600)
        f = f0(mono[a:b], sr, nt["hz"])
        cents = 1200 * math.log2(f / nt["hz"]) if f > 0 else float("nan")
        errs.append(cents)
        worst.append((abs(cents) if cents == cents else 9999, nt, round(f, 2)))
    errs = np.array(errs)
    worst.sort(key=lambda w: -w[0])
    return {"layer": label, "notes_checked": int(len(errs)), "silent_notes": int(np.isnan(errs).sum()),
            "mean_abs_cents": round(float(np.nanmean(np.abs(errs))), 2), "max_abs_cents": round(float(np.nanmax(np.abs(errs))), 2),
            "within_15_cents": int((np.abs(errs) <= 15).sum()),
            "worst": [{"bar": w[1]["bar"], "step": w[1]["step"], "expected_hz": round(w[1]["hz"], 2), "measured_hz": w[2], "cents": round(w[0], 1)} for w in worst[:4]]}


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else "src/song.js"
    res = [check(src, "LEAD_TUNES", 64, "lead"), check(src, "BELL_TUNES", 128, "bell")]
    print(json.dumps(res, indent=1))
    (ROOT / "experiments" / "tmp" / "pitchcheck.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
