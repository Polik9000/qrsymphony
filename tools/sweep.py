"""A/B parameter sweeps: apply text patches to the song source, render every variant, and compare
objective metrics plus the aesthetics *proxy* model (see tools/aesthetics.py — not listening).

    python tools/sweep.py experiments/sweeps/<file>.json        # {"base": "src/song.js", "variants": {"name": [["old","new"], ...]}}

Each patch must match exactly once.  Results are appended to experiments/sweeps.csv.
"""
from __future__ import annotations

import csv
import datetime
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import aesthetics  # noqa: E402
import analyze  # noqa: E402


def main():
    spec = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    base = (ROOT / spec.get("base", "src/song.js")).read_text(encoding="utf-8")
    work = ROOT / "experiments" / "tmp" / "sweep"
    work.mkdir(parents=True, exist_ok=True)
    jobs = {"base": base}
    for name, patches in spec["variants"].items():
        code = base
        for old, new in patches:
            assert code.count(old) == 1, f"{name}: patch target occurs {code.count(old)} times: {old[:60]!r}"
            code = code.replace(old, new)
        jobs[name] = code

    def render(item):
        name, code = item
        safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in name)      # names become file names
        js, wav = work / f"{safe}.js", work / f"{safe}.wav"
        js.write_text(code, encoding="utf-8")
        subprocess.run(["node", str(ROOT / "tools" / "render.mjs"), str(js), "--out", str(wav), "--quiet"], check=True, cwd=ROOT)
        return name, str(wav)

    with ThreadPoolExecutor(max_workers=8) as ex:
        wavs = dict(ex.map(render, jobs.items()))
    scores = aesthetics.score(list(wavs.values()))
    rows = []
    for name, wav in wavs.items():
        m = analyze.analyze(wav, 125)
        a = scores[wav]["mean"]
        rows.append({"time": datetime.datetime.now().isoformat(timespec="seconds"), "sweep": Path(sys.argv[1]).stem, "variant": name,
                     "PQ": a["PQ"], "CE": a["CE"], "PC": a["PC"], "CU": a["CU"], "lufs": m["lufs_integrated"], "peak": max(m["peak_dbfs"]),
                     "crest": m["crest_factor_db"], "tilt": m["spectral_tilt_db_per_octave"], "corr": m["stereo_correlation"],
                     "hi_6_12k": m["band_energy_pct"]["high_6k_12k"], "sub": m["band_energy_pct"]["sub_20_60"]})
    out = ROOT / "experiments" / "sweeps.csv"
    new = not out.exists()
    with out.open("a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, list(rows[0]))
        if new:
            w.writeheader()
        w.writerows(rows)
    b = rows[0]
    print(f"{'variant':28} {'PQ':>6} {'CE':>6} {'dPQ':>6} {'dCE':>6} {'LUFS':>7} {'crest':>6} {'tilt':>6} {'6-12k%':>7}")
    for r in rows:
        print(f"{r['variant']:28} {r['PQ']:6.2f} {r['CE']:6.2f} {r['PQ'] - b['PQ']:+6.2f} {r['CE'] - b['CE']:+6.2f} {r['lufs']:7.2f} {r['crest']:6.2f} {r['tilt']:6.2f} {r['hi_6_12k']:7.2f}")


if __name__ == "__main__":
    main()
