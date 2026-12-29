"""Is every note the page plays the note the score says, and is it in tune?

    python tools/pitchcheck.py build/<name>.js [--voices 0,1,4] [--json out.json]

1. Round trip: the notes the page's decoder reads from the packed text must equal what tools/compose.py packed
   (build/<name>.expect.json) - two independent implementations (JavaScript and Python), including the chords of the
   figured bass.
2. Tuning: every voice is rendered alone and without the hall; the fundamental of each sounded note is measured by
   autocorrelation and compared with equal temperament (A = 440 Hz).  Trills are skipped.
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
TMP = ROOT / "experiments" / "tmp" / "pitch"


def f0(x: np.ndarray, sr: int, guess: float) -> float:
    """Autocorrelation pitch near an expected value (searching +-4 semitones)."""
    x = x - x.mean()
    if len(x) < 256 or np.abs(x).max() < 1e-5:
        return 0.0
    n = len(x)
    spec = np.fft.rfft(x * np.hanning(n), 4 * n)
    ac = np.fft.irfft(np.abs(spec) ** 2)
    lo, hi = int(sr / (guess * 1.26)), int(sr / (guess / 1.26)) + 2
    k = int(np.argmax(ac[lo:hi])) + lo
    a, b, c = ac[k - 1], ac[k], ac[k + 1]
    k += 0.5 * (a - c) / (a - 2 * b + c + 1e-20)
    return sr / k


def render(js: Path, mask: int, tag: str) -> tuple[np.ndarray, int, dict]:
    TMP.mkdir(parents=True, exist_ok=True)
    wav, notes = TMP / f"{js.stem}-{tag}.wav", TMP / f"{js.stem}-{tag}.json"
    subprocess.run(["node", str(ROOT / "tools" / "render.mjs"), str(js), "--layers", str(mask), "--dry", "--fast", "--float", str(wav),
                    "--notes", str(notes), "--quiet"], check=True, cwd=ROOT)
    sr, x = wavfile.read(wav)
    return x.astype(np.float64).mean(axis=1), sr, json.loads(notes.read_text(encoding="utf-8"))


def roundtrip(js: Path, dump: dict) -> dict:
    exp = json.loads(js.with_suffix(".expect.json").read_text(encoding="utf-8"))
    res = {"parts": [], "chords_checked": 0, "chord_mismatches": 0}
    for p, want in enumerate(exp["written"]):
        got = [(n[0], n[1], n[2], n[3]) for n in dump["written"][p]]
        want = [tuple(n) for n in want]
        res["parts"].append({"part": p, "notes": len(want), "identical": got == want,
                             "first_difference": next(((a, b) for a, b in zip(got, want) if a != b), None) if got != want else None})
    for t, (b, mask) in exp["chords"].items():
        res["chords_checked"] += 1
        if dump["bass"][int(t)] != b or dump["chord"][int(t)] != mask:
            res["chord_mismatches"] += 1
    res["ok"] = all(p["identical"] for p in res["parts"]) and not res["chord_mismatches"]
    return res


def check_voice(js: Path, v: int) -> dict:
    x, sr, dump = render(js, 1 << v, f"v{v}")
    errs, worst, silent, skipped = [], [], 0, 0
    mine = [n for n in dump["sounded"] if n[0] == v]
    for k, (voice, t, length, pitch, touch, begin, flags, samples) in enumerate(mine):
        if flags & 1:                                   # trills: not a single pitch
            continue
        sounding = samples * (0.5 if flags & 2 else 0.97)          # staccato notes sound for half their length
        # the window: the second half of the note, ending before the next note of this voice can begin
        # (players enter up to 1300 samples apart, so the next onset is taken 1300 samples early)
        nxt = mine[k + 1][5] - 1300 if k + 1 < len(mine) else 10 ** 12
        hz = 440 * 2 ** ((pitch - 69) / 12)
        a = begin + int(sounding * 0.4)
        b = min(begin + int(sounding * 0.95), nxt, a + 9600)
        if b - a < max(960, 3 * sr / hz):              # too short to measure reliably: at least 20 ms and 3 periods
            skipped += 1
            continue
        f = f0(x[a:b], sr, hz)
        if f <= 0:
            silent += 1
            continue
        cents = 1200 * math.log2(f / hz)
        errs.append(cents)
        worst.append((abs(cents), t, pitch, round(f, 2), round(cents, 1)))
    worst.sort(reverse=True)
    e = np.array(errs) if errs else np.zeros(1)
    return {"voice": v, "notes_checked": len(errs), "too_short": skipped, "silent": silent, "mean_cents": round(float(e.mean()), 2),
            "mean_abs_cents": round(float(np.abs(e).mean()), 2), "max_abs_cents": round(float(np.abs(e).max()), 2),
            "within_15_cents": int((np.abs(e) <= 15).sum()) if errs else 0,
            "worst": [{"tick": w[1], "midi": w[2], "measured_hz": w[3], "cents": w[4]} for w in worst[:3]]}


def main():
    js = Path(sys.argv[1])
    js = js if js.is_absolute() else (Path.cwd() / js)
    exp = json.loads(js.with_suffix(".expect.json").read_text(encoding="utf-8"))
    nv = len(exp["voices"])
    which = [int(v) for v in sys.argv[sys.argv.index("--voices") + 1].split(",")] if "--voices" in sys.argv else list(range(nv))
    _, _, dump = render(js, -1, "all")
    rt = roundtrip(js, dump)
    measured = js
    if "--isolate" in sys.argv:
        # Measurement only: in fast passages the previous note of the same voice is still sounding (the fortepiano's
        # damper falls slowly, bowed and blown notes have a release) and pulls the measured pitch towards itself.
        # To measure the pitch of each note on its own, a copy with a fast damper and short releases is measured.
        code = js.read_text(encoding="utf-8")
        for old, new in (("if (k > length) fade *= .9999;", "if (k > length) fade *= .995;"),
                         ("[3, .004, .004, 2600, 2600, .03, .3, 600, 2],", "[3, .004, .004, 2600, 300, .03, .3, 600, 2],"),
                         ("[1, 0, .003, 1600, 3000, .08, .4, 0, 1.5]", "[1, 0, .003, 1600, 300, .08, .4, 0, 1.5]")):
            assert code.count(old) == 1, f"--isolate: {old!r} not found exactly once"
            code = code.replace(old, new)
        measured = TMP / f"{js.stem}-isolated.js"
        TMP.mkdir(parents=True, exist_ok=True)
        measured.write_text(code, encoding="utf-8")
        measured.with_suffix(".expect.json").write_text(js.with_suffix(".expect.json").read_text(encoding="utf-8"), encoding="utf-8")
    with ThreadPoolExecutor(max_workers=8) as ex:
        rows = list(ex.map(lambda v: check_voice(measured, v), which))
    for r in rows:
        r["name"] = exp["voices"][r["voice"]][0]
        r["instrument"] = exp["voices"][r["voice"]][1]
    out = {"roundtrip": rt, "voices": rows, "isolated": "--isolate" in sys.argv, "sounded_notes": len(dump["sounded"]),
           "summary": {"notes_checked": sum(r["notes_checked"] for r in rows), "too_short": sum(r["too_short"] for r in rows),
                       "within_15_cents": sum(r["within_15_cents"] for r in rows),
                       "silent": sum(r["silent"] for r in rows), "max_abs_cents": max(r["max_abs_cents"] for r in rows)}}
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("round trip:", "OK" if rt["ok"] else "MISMATCH", [(p["part"], p["notes"], p["identical"]) for p in rt["parts"]],
          f"chords {rt['chords_checked'] - rt['chord_mismatches']}/{rt['chords_checked']}")
    if not rt["ok"]:
        print(json.dumps(rt, indent=1)[:1500])
    print(f"{'voice':6} {'instrument':11} {'notes':>5} {'silent':>6} {'mean':>7} {'|mean|':>7} {'max':>7} {'<=15c':>6}")
    for r in rows:
        print(f"{r['name']:6} {r['instrument']:11} {r['notes_checked']:5d} {r['silent']:6d} {r['mean_cents']:7.2f} {r['mean_abs_cents']:7.2f} "
              f"{r['max_abs_cents']:7.2f} {r['within_15_cents']:6d}   worst {r['worst'][:1]}")
    print("summary:", out["summary"])


if __name__ == "__main__":
    main()
