"""Symbolic proof-reading of the composition (a stand-in for hearing wrong notes).

    python tools/lint_score.py build/<name>.js [--order 1,2,3,0] [--json out.json]

Works on what the page's own decoder read from the packed score (written parts + the chords of the figured bass):

  * parallel perfect fifths / octaves between every pair of written parts (both parts moving the same way)
  * notes on the beat that do not belong to the chord of the figured bass (listed for review: appoggiaturas and
    passing notes are welcome, but each one should be intended)
  * range of every part
  * voice crossing between neighbouring parts, with --order giving the parts from top to bottom (choral writing)
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAMES = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]


def name(p: int) -> str:
    return f"{NAMES[p % 12]}{p // 12 - 1}"


def where(t: int, bar: int) -> str:
    return f"bar {t // bar + 1} beat {(t % bar) / 4 + 1:g}"


def lint(js: Path, order: list[int] | None = None) -> dict:
    tmp = ROOT / "experiments" / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    dump_file = tmp / f"lint-{js.stem}.json"
    subprocess.run(["node", str(ROOT / "tools" / "render.mjs"), str(js), "--layers", "0", "--fast", "--notes", str(dump_file), "--quiet"],
                   check=True, cwd=ROOT)
    dump = json.loads(dump_file.read_text(encoding="utf-8"))
    exp = json.loads(js.with_suffix(".expect.json").read_text(encoding="utf-8"))
    bar, total = exp["bar"], exp["ticks"]
    parts = dump["written"]
    grid = []                                    # sounding pitch of every part at every sixteenth
    for notes in parts:
        g = [None] * total
        for t, p, n, *_ in notes:
            for k in range(n):
                if t + k < total:
                    g[t + k] = p
        grid.append(g)
    onsets = [{t for t, *_ in notes} for notes in parts]

    parallels = []
    for a in range(len(parts)):
        for b in range(a + 1, len(parts)):
            for t in range(1, total):
                pa0, pa1, pb0, pb1 = grid[a][t - 1], grid[a][t], grid[b][t - 1], grid[b][t]
                if None in (pa0, pa1, pb0, pb1) or pa0 == pa1 or pb0 == pb1:
                    continue
                if (pa1 - pa0 > 0) != (pb1 - pb0 > 0):
                    continue
                i0, i1 = abs(pa0 - pb0) % 12, abs(pa1 - pb1) % 12
                if i0 == i1 and i0 in (0, 7):
                    parallels.append({"parts": [a, b], "at": where(t, bar), "interval": "octaves" if i0 == 0 else "fifths",
                                      "notes": f"{name(pa0)}-{name(pa1)} / {name(pb0)}-{name(pb1)}"})

    offchord, on_beat, in_chord = [], 0, 0
    for p, notes in enumerate(parts):
        if p == 0:
            continue
        for t, pitch, n, *_ in notes:
            mask = dump["chord"][t] if t < len(dump["chord"]) else None
            if mask is None or t % 4:
                continue
            on_beat += 1
            if mask >> pitch % 12 & 1:
                in_chord += 1
            else:
                offchord.append({"part": p, "at": where(t, bar), "note": name(pitch), "sixteenths": n,
                                 "chord": " ".join(NAMES[i] for i in range(12) if mask >> i & 1), "strong": t % 8 == 0})

    ranges = [{"part": p, "low": name(min(n[1] for n in notes)), "high": name(max(n[1] for n in notes)), "notes": len(notes)} if notes else
              {"part": p, "notes": 0} for p, notes in enumerate(parts)]
    crossings = []
    if order:
        for hi, lo in zip(order, order[1:]):
            for t in range(total):
                if grid[hi][t] is not None and grid[lo][t] is not None and grid[hi][t] < grid[lo][t]:
                    if not crossings or crossings[-1]["parts"] != [hi, lo] or crossings[-1]["_t"] != t - 1:
                        crossings.append({"parts": [hi, lo], "at": where(t, bar), "_t": t})
                    else:
                        crossings[-1]["_t"] = t
        for c in crossings:
            c.pop("_t")
    return {"parallels": parallels, "on_beat_notes": on_beat, "on_beat_in_chord": in_chord, "off_chord_on_beat": offchord,
            "ranges": ranges, "crossings": crossings}


if __name__ == "__main__":
    js = Path(sys.argv[1])
    js = js if js.is_absolute() else Path.cwd() / js
    order = [int(x) for x in sys.argv[sys.argv.index("--order") + 1].split(",")] if "--order" in sys.argv else None
    r = lint(js, order)
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(r, indent=1), encoding="utf-8")
    print(f"parallel fifths/octaves: {len(r['parallels'])}")
    for x in r["parallels"]:
        print(f"   parts {x['parts']} {x['at']}: {x['interval']}  {x['notes']}")
    print(f"notes on the beat: {r['on_beat_notes']}, in the chord: {r['on_beat_in_chord']}; not in the chord:")
    for x in r["off_chord_on_beat"]:
        print(f"   part {x['part']} {x['at']}{' (strong)' if x['strong'] else ''}: {x['note']} ({x['sixteenths']}/16) over [{x['chord']}]")
    print("ranges:", ", ".join(f"part {x['part']}: {x.get('low', '-')}..{x.get('high', '-')}" for x in r["ranges"]))
    if order:
        print(f"voice crossings: {len(r['crossings'])}", r["crossings"][:6])
