"""Derive the expected harmony of every bar from the song source (the CHORDS string), for the analyzer.

    python tools/score.py src/song.js > score.json

Mirrors the rules in the source: one character per bar = chord root as a scale degree of D natural minor;
'p'-'v' raise the 7th degree (major dominant), 'P'-'V' raise the 3rd degree (Picardy); sections 6-8 sound a tone higher.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

NOTE = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
SCALE = [0, 2, 3, 5, 7, 8, 10]
SECTIONS = ["Prelude", "Groove", "Theme", "Theme'", "Lift", "Breakdown", "Finale", "Finale'", "Coda"]


def chords_from_source(src: str) -> str:
    m = re.search(r"const CHORDS\s*=([^;]+);", src)
    body = "".join(line.split("//")[0] for line in m.group(1).splitlines())   # comments may contain apostrophes
    return "".join(re.findall(r"'([^']*)'", body))


def score(src_path: str, bpm: float = 125, tonic_pc: int = 2) -> dict:
    chords = chords_from_source(Path(src_path).read_text(encoding="utf-8"))
    bars = []
    for b, ch in enumerate(chords):
        c = ord(ch)
        root = c % 16
        alt = 6 if c > 96 else 2 if c > 64 else 9
        key = 2 if b // 8 > 5 else 0
        pc = lambda d: (tonic_pc + SCALE[d % 7] + (1 if d % 7 == alt else 0) + key) % 12
        triad = [pc(root), pc(root + 2), pc(root + 4)]
        third = (triad[1] - triad[0]) % 12
        fifth = (triad[2] - triad[0]) % 12
        quality = {(4, 7): "", (3, 7): "m", (3, 6): "dim", (4, 8): "aug"}.get((third, fifth), "?")
        bars.append({"name": NOTE[triad[0]] + quality, "pcs": triad, "scale": sorted({pc(d) for d in range(7)}), "section": b // 8})
    return {"bpm": bpm, "bars": bars, "sections": [(n, i * 8) for i, n in enumerate(SECTIONS)],
            "expected_keys": ["D minor"] * 6 + ["E minor"] * 3}


if __name__ == "__main__":
    print(json.dumps(score(sys.argv[1]), indent=1))
