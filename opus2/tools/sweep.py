"""A/B variants of the engine (or of a score) on one piece, judged by the two models and by level figures.

    python tools/sweep.py experiments/sweeps/<file>.json

    {"score": "src/scores/proto_vocal.py",          the piece to render
     "segment": [7.3, 44],                          optional: seconds to judge (default: all)
     "variants": {"name": [["old text", "new text"], ...], ...}}

Each patch is applied to src/engine.js (or, if the old text starts with "score:", to the score file) and must match
exactly once.  Every variant is composed, rendered through the real engine and scored with
  * Audiobox Aesthetics  PQ / CE          (tools/aesthetics.py - a model, not listening)
  * the AudioSet tagger  family scores    (tools/ears.py - a model, not listening)
Results are appended to experiments/sweeps.csv.  Rendered files are not kept.
"""
from __future__ import annotations

import csv
import datetime
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from scipy.io import wavfile

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import aesthetics  # noqa: E402
import analyze  # noqa: E402
import compose  # noqa: E402
import ears  # noqa: E402

FAMS = ["singing", "synthetic_singing", "synth", "classical", "keyboard", "plucked", "strings", "woodwind", "organ", "electronic"]


def main():
    spec_file = Path(sys.argv[1])
    spec = json.loads(spec_file.read_text(encoding="utf-8"))
    engine = (ROOT / "src" / "engine.js").read_text(encoding="utf-8")
    score_src = (ROOT / spec["score"]).read_text(encoding="utf-8")
    work = ROOT / "experiments" / "tmp" / "sweep"
    work.mkdir(parents=True, exist_ok=True)
    jobs = {"base": []}
    jobs.update(spec["variants"])

    def build(item):
        name, patches = item
        safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in name)
        e, sc = engine, score_src
        for old, new in patches:
            if old.startswith("score:"):
                old = old[6:]
                assert sc.count(old) == 1, f"{name}: score patch target occurs {sc.count(old)} times: {old[:60]!r}"
                sc = sc.replace(old, new)
            else:
                assert e.count(old) == 1, f"{name}: patch target occurs {e.count(old)} times: {old[:60]!r}"
                e = e.replace(old, new)
        ef, sf, js, wav = work / f"{safe}.engine.js", work / f"{safe}.score.py", work / f"{safe}.js", work / f"{safe}.wav"
        ef.write_text(e, encoding="utf-8"); sf.write_text(sc, encoding="utf-8")
        compose.compose(sf, js, False, ef, quiet=True)
        subprocess.run(["node", str(ROOT / "tools" / "render.mjs"), str(js), "--out", str(wav), "--fast", "--quiet"], check=True, cwd=ROOT)
        if spec.get("segment"):
            sr, x = wavfile.read(wav)
            a, b = spec["segment"]
            wavfile.write(wav, sr, x[int(a * sr): int(b * sr)])
        return name, str(wav)

    with ThreadPoolExecutor(max_workers=6) as ex:
        wavs = dict(ex.map(build, jobs.items()))
    scores = aesthetics.score(list(wavs.values()))
    rows = []
    for name, wav in wavs.items():
        m = analyze.analyze(wav, None)
        a = scores[wav]["mean"]
        t = ears.tag(wav)
        row = {"time": datetime.datetime.now().isoformat(timespec="seconds"), "sweep": spec_file.stem, "variant": name,
               "PQ": a["PQ"], "CE": a["CE"], "lufs": m["lufs_integrated"], "peak": max(m["peak_dbfs"]), "crest": m["crest_factor_db"],
               "tilt": m["spectral_tilt_db_per_octave"], "top": "; ".join(f"{l} {s}" for l, s in t["top"][1:5])}
        row.update({f: t["families"][f]["score"] for f in FAMS})
        rows.append(row)
    out = ROOT / "experiments" / "sweeps.csv"
    new = not out.exists()
    with out.open("a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, list(rows[0]))
        if new:
            w.writeheader()
        w.writerows(rows)
    show = spec.get("show", ["singing", "synth", "organ", "classical", "keyboard", "strings", "woodwind", "electronic"])
    b = rows[0]
    print(f"{'variant':26} {'PQ':>5} {'CE':>5} {'dPQ':>6} {'dCE':>6} {'LUFS':>6} " + " ".join(f"{f[:7]:>7}" for f in show) + "  top labels")
    for r in rows:
        print(f"{r['variant']:26} {r['PQ']:5.2f} {r['CE']:5.2f} {r['PQ'] - b['PQ']:+6.2f} {r['CE'] - b['CE']:+6.2f} {r['lufs']:6.1f} "
              + " ".join(f"{r[f]:7.3f}" for f in show) + "  " + r["top"])
    for w in wavs.values():
        Path(w).unlink(missing_ok=True)


if __name__ == "__main__":
    main()
