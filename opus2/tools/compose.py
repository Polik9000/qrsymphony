"""Turn a readable score into the packed text the page reads, and write the complete page source.

    python tools/compose.py src/scores/<name>.py [--out build/<name>.js] [--print]

The score file is plain Python that defines:

    TITLE, TEMPO (quarter notes per minute), KEY ("G" = G major, "d" = D minor), optional BAR (sixteenths per bar, 16)
    PARTS     list of strings; PARTS[0] is the figured bass, PARTS[1] the melody, further ones are extra lines
    VOICES    list of (name, instrument, role, pattern, register, level, seat)
    SECTIONS  list of (bars, "voice names", dynamics at start 0-9, dynamics at end 0-9, ritardando 0-9)
    LYRICS    syllables separated by spaces (only for sung pieces), e.g. "a le lu ja"

Notation of a part (tokens separated by blanks):

    g'4      note: name (c d e f g a b, with # or b: f# bb), octave marks (' up, , down; plain c = C3, c' = middle C),
             length (1 2 4 8 16, a dot adds half; left out = same as the note before)
    r8       rest
    |        bar line (checked)
    KD  Ke   change of key from here on, in every part (capital = major, small = minor)
    suffixes after the length:  t trill   ! staccato   * a new syllable starts (sung parts)
                                /6 /64 /7 /65 /43 /2  figure of a bass note   /-  passing bass note (chord stays)

Accidentals are always written out (in G major the F sharp is "f#"); the packer works out which notes belong to the
key and stores only the exceptions.
"""
from __future__ import annotations

import json
import re
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DUR = [1, 2, 3, 4, 6, 8, 12, 16]
SCALES = [[0, 2, 4, 5, 7, 9, 11], [0, 2, 3, 5, 7, 8, 11]]
LETTERS = "cdefgab"
NATURAL = {"c": 0, "d": 2, "e": 4, "f": 5, "g": 7, "a": 9, "b": 11}
FIGURE = {"": 0, "6": 1, "64": 2, "7": 3, "65": 4, "43": 5, "2": 6}
FIGURE_STEPS = ["24", "25", "35", "246", "245", "235", "135"]
LENGTH = {"16": 1, "8": 2, "8.": 3, "4": 4, "4.": 6, "2": 8, "2.": 12, "1": 16}
B36 = "0123456789abcdefghijklmnopqrstuvwxyz"
INSTRUMENTS = {"fortepiano": 0, "pizzicato": 1, "strings": 2, "flute": 3}
NOTE_NAMES = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]

NOTE_RE = re.compile(r"^([a-g])([#b]?)([',]*)(\d+\.?)?([t!*]*)(?:/(\S+))?$")
REST_RE = re.compile(r"^r(\d+\.?)?$")
KEY_RE = re.compile(r"^K([A-Ga-g])([#b]?)$")


def parse_key(name: str) -> tuple[int, int, int]:
    """'G' -> (pitch class, mode, letter index);  capital = major, small = minor."""
    letter, acc = name[0], name[1:]
    pc = (NATURAL[letter.lower()] + {"": 0, "#": 1, "b": -1}[acc]) % 12
    return pc, 0 if letter.isupper() else 1, LETTERS.index(letter.lower())


def parse_part(text: str, bar: int, label: str) -> tuple[list[dict], list[tuple[int, str]]]:
    """-> (events, key changes).  An event: {t, n, midi (None = rest), letter, flags, figure, passing}."""
    events, keys = [], []
    t, n, bars = 0, 4, 0
    for tok in text.split():
        if tok == "|":
            bars += 1
            if t != bars * bar:
                raise SystemExit(f"{label}: bar {bars} ends at sixteenth {t}, expected {bars * bar}")
            continue
        m = KEY_RE.match(tok)
        if m:
            keys.append((t, m.group(1) + m.group(2)))
            continue
        m = REST_RE.match(tok)
        if m:
            if m.group(1):
                n = LENGTH[m.group(1)]
            events.append({"t": t, "n": n, "midi": None})
            t += n
            continue
        m = NOTE_RE.match(tok)
        if not m:
            raise SystemExit(f"{label}: cannot read {tok!r} (bar {bars + 1})")
        letter, acc, marks, length, suffix, fig = m.groups()
        if length:
            if length not in LENGTH:
                raise SystemExit(f"{label}: length {length!r} in {tok!r} (bar {bars + 1})")
            n = LENGTH[length]
        octave = 3 + marks.count("'") - marks.count(",")
        midi = 12 * (octave + 1) + NATURAL[letter] + {"": 0, "#": 1, "b": -1}[acc]
        flags = (1 if "t" in suffix else 0) | (2 if ("!" in suffix or "*" in suffix) else 0)
        ev = {"t": t, "n": n, "midi": midi, "letter": LETTERS.index(letter), "flags": flags, "figure": 0, "passing": False, "bar": bars + 1}
        if fig is not None:
            if fig == "-":
                ev["passing"] = True
            elif fig in FIGURE:
                ev["figure"] = FIGURE[fig]
            else:
                raise SystemExit(f"{label}: unknown figure /{fig} in {tok!r}")
        events.append(ev)
        t += n
    return events, keys


def key_path(old: tuple[int, int, int], new: tuple[int, int, int]) -> list[tuple[int, int, int]]:
    """Keys to step through so that each hop lands on a degree of the scale just left (what the page's decoder can do)."""
    def hop_ok(a, b):
        return (a[0] + SCALES[a[1]][(b[2] - a[2]) % 7]) % 12 == b[0]
    if hop_ok(old, new):
        return [new]
    for letter in range(7):
        for acc in (0, 1, -1):
            for mode in (0, 1):
                mid = ((NATURAL[LETTERS[letter]] + acc) % 12, mode, letter)
                if hop_ok(old, mid) and hop_ok(mid, new):
                    return [mid, new]
    raise SystemExit(f"no key path from {old} to {new}")


def pack_part(events: list[dict], keys: list[tuple[int, tuple[int, int, int]]], key0: tuple[int, int, int], label: str, is_bass: bool):
    """Simulate the page's decoder and emit one character per note.  -> (text, notes [(t, midi, n, flags)], chords)"""
    out = []
    pc, mode, letter0 = key0
    tonic, degree = 12 + pc, 28
    pending = list(keys)
    notes, chords = [], {}
    harmony = 0
    rest_run = 0

    def flush_rest():
        nonlocal rest_run
        while rest_run:
            n = max(d for d in DUR if d <= rest_run)
            out.append(chr(33 + 72 + DUR.index(n)))
            rest_run -= n

    def pitch(d: int) -> int:
        return tonic + 12 * (d // 7) + SCALES[mode][d % 7]

    for ev in events:
        while pending and pending[0][0] <= ev["t"]:
            _, new = pending.pop(0)
            for step in key_path((pc, mode, letter0), new):
                n = (step[2] - letter0) % 7
                flush_rest()
                out.append("w" + chr(33 + n + 9 * step[1]))
                tonic += SCALES[mode][n] - 12
                degree += 7 - n
                pc, mode, letter0 = step
        if ev["midi"] is None:
            rest_run += ev["n"]
            continue
        flush_rest()
        if ev["n"] not in DUR:
            raise SystemExit(f"{label}: a note of {ev['n']} sixteenths (bar {ev['bar']}) cannot be written; split it")
        idx = (ev["letter"] - letter0) % 7
        k = round((ev["midi"] - tonic - SCALES[mode][idx]) / 12)
        d = 7 * k + idx
        acc = ev["midi"] - pitch(d)
        if abs(acc) > 1:
            raise SystemExit(f"{label}: bar {ev['bar']}: note {ev['midi']} is {acc:+d} semitones off its scale degree")
        delta = d - degree
        while delta > 4:
            out.append("q"); delta -= 7
        while delta < -4:
            out.append("r"); delta += 7
        if acc:
            out.append("s" if acc > 0 else "t")
        if ev["flags"] & 1:
            out.append("u")
        if ev["flags"] & 2:
            out.append("v")
        if ev["figure"]:
            out.append(chr(33 + 86 + ev["figure"]))
        if ev["passing"]:
            out.append("~")
        out.append(chr(33 + DUR.index(ev["n"]) * 9 + delta + 4))
        degree = d
        notes.append((ev["t"], ev["midi"], ev["n"], ev["flags"]))
        if is_bass:
            prev = chords.get(ev["t"] - 1)
            if not ev["passing"] and (ev["figure"] or prev is None or prev[0] != ev["midi"]):
                harmony = 1 << ev["midi"] % 12
                for s in FIGURE_STEPS[ev["figure"]]:
                    harmony |= 1 << pitch(d + int(s)) % 12
            for j in range(ev["n"]):
                chords[ev["t"] + j] = (ev["midi"], harmony)
    return "".join(out), notes, chords


def chord_name(mask: int) -> str:
    return "".join(NOTE_NAMES[i] + " " for i in range(12) if mask >> i & 1).strip()


def compose(score_file: Path, out_file: Path | None = None, show: bool = False, engine_file: Path | None = None, quiet: bool = False) -> dict:
    sc = runpy.run_path(str(score_file))
    bar = sc.get("BAR", 16)
    key0 = parse_key(sc["KEY"])
    parsed, all_keys = [], []
    for p, text in enumerate(sc["PARTS"]):
        ev, keys = parse_part(text, bar, f"part {p}")
        parsed.append(ev)
        all_keys += keys
    key_list = sorted({(t, name) for t, name in all_keys})
    keys = [(t, parse_key(name)) for t, name in key_list]
    texts, notes, chords = [], [], {}
    for p, ev in enumerate(parsed):
        text, nts, ch = pack_part(ev, keys, key0, f"part {p}", p == 0)
        texts.append(text)
        notes.append(nts)
        if p == 0:
            chords = ch
    total = max((e[-1]["t"] + e[-1]["n"]) for e in parsed if e)
    bars_total = -(-total // bar)

    names = [v[0] for v in sc["VOICES"]]
    assert len(names) == len(set(names)), "duplicate voice name"
    assert len(names) <= 20, "at most 20 voices"
    vtext = ""
    for name, ins, role, pattern, register, level, seat in sc["VOICES"]:
        for x in (INSTRUMENTS[ins], role, pattern, register, level, seat):
            assert 0 <= x < 10, f"voice {name}: value {x} out of range (one digit each)"
            vtext += B36[x]
    stext, bars_sum = "", 0
    for bars, who, d0, d1, rit in sc["SECTIONS"]:
        mask = 0
        for w in who.split():
            mask |= 1 << names.index(w)
        m36 = ""
        for _ in range(4):
            m36 = B36[mask % 36] + m36
            mask //= 36
        assert 0 < bars < 10 and 0 <= d0 <= 9 and 0 <= d1 <= 9 and 0 <= rit <= 9, "bars per section 1-9"
        stext += B36[bars] + m36 + str(d0) + str(d1) + str(rit)
        bars_sum += bars
    if bars_sum != bars_total:
        raise SystemExit(f"sections cover {bars_sum} bars, the parts are {bars_total} bars long")

    # the description at the top of the score file travels along as a comment (it is dropped by the minifier)
    about = []
    for line in score_file.read_text(encoding="utf-8").splitlines():
        if not line.startswith("#"):
            break
        about.append("//" + line[1:])
    block = ("/*SCORE*/\n"
             + "".join(a + "\n" for a in about)
             + "// (written with tools/compose.py from " + score_file.name + ": PARTS[0] is the figured bass, PARTS[1] the melody)\n"
             f"const TITLE = {json.dumps(sc['TITLE'])}, TEMPO = {sc['TEMPO']}, TONIC = {12 + key0[0]}, MODE = {key0[1]};\n"
             "const PARTS = [\n" + ",\n".join("  " + json.dumps(t) for t in texts) + "\n];\n"
             f"const VOICES = {json.dumps(vtext)};\n"
             f"const SECTIONS = {json.dumps(stext)};\n"
             + (f"const LYRICS = {json.dumps(sc['LYRICS'])};\n" if "LYRICS" in sc else "")
             + "/*END*/")
    engine = (engine_file or ROOT / "src" / "engine.js").read_text(encoding="utf-8")
    head, rest = engine.split("/*SCORE*/", 1)
    _, tail = rest.split("/*END*/", 1)
    out_file = out_file or ROOT / "build" / (score_file.stem + ".js")
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(head + block + tail, encoding="utf-8")
    expect = {"title": sc["TITLE"], "tempo": sc["TEMPO"], "bar": bar, "bars": bars_total, "ticks": total, "keys": key_list,
              "written": [[list(n) for n in part] for part in notes],
              "chords": {str(t): list(v) for t, v in chords.items()},
              "voices": [list(v) for v in sc["VOICES"]], "sections": [list(s) for s in sc["SECTIONS"]],
              "packed_chars": {"parts": [len(t) for t in texts], "voices": len(vtext), "sections": len(stext)}}
    out_file.with_suffix(".expect.json").write_text(json.dumps(expect), encoding="utf-8")
    if show:
        print(f"{sc['TITLE']}: {bars_total} bars, {total} sixteenths, tempo {sc['TEMPO']}, "
              f"{bars_total * bar * 15 / sc['TEMPO']:.1f} s; keys {key_list}")
        for b in range(bars_total):
            cells = []
            prev = None
            for t in range(b * bar, (b + 1) * bar):
                c = chords.get(t)
                if c and c != prev:
                    cells.append(f"{(t - b * bar) / 4 + 1:g}:{NOTE_NAMES[c[0] % 12]}[{chord_name(c[1])}]")
                prev = c
            print(f"  bar {b + 1:3d}  " + "  ".join(cells))
    if not quiet:
      print(json.dumps({"out": str(out_file), "bars": bars_total, "seconds": round(bars_total * bar * 15 / sc["TEMPO"], 1),
                      "chars": expect["packed_chars"], "notes": [len(n) for n in notes]}))
    return expect


if __name__ == "__main__":
    argv = sys.argv[1:]
    out = None
    if "--out" in argv:
        i = argv.index("--out"); out = Path(argv[i + 1]); del argv[i:i + 2]
    show = "--print" in argv
    args = [a for a in argv if not a.startswith("--")]
    compose(Path(args[0]), out, show)
