"""Write experiments/README.md: the record of what was tried, with every table generated from the logged data.

    python tools/experiment_docs.py
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
E = ROOT / "experiments"

SWEEP_TITLES = {
    "01-choir": ("Voice development 1 — what makes the choir a choir? (vocal prototype, bars 3-12)", ["singing", "synth", "organ"]),
    "02-consonants": ("Voice development 2 — stops and noise consonants, other texts (vocal prototype)", ["singing", "synth", "organ"]),
    "03-voices": ("Voice development 3 — soloists, the swap test and the oscillator control (vocal prototype)", ["singing", "synth", "organ"]),
    "04-tutti": ("Calibration of the classical prototype — the orchestral tutti (bars 9-16)", ["strings", "keyboard", "organ", "electronic"]),
    "05-lean": ("Slimming the engine — which sound features measurably matter? (classical prototype)", ["keyboard", "organ", "electronic"]),
    "06-fortepiano": ("Iteration 2 — the fortepiano's string model (solo opening, bars 1-8)", ["keyboard", "synth", "electronic"]),
    "07-fortepiano2": ("Iteration 2, confirmation of combinations", ["keyboard", "synth", "electronic"]),
    "08-strings": ("Iteration 3 — string section and flute (development, bars 29-42)", ["strings", "organ", "keyboard", "electronic"]),
    "09-performance": ("Iteration 4 — performance rules (whole piece)", ["keyboard", "organ", "electronic"]),
    "10-hall": ("Iteration 5 — the hall (whole piece)", ["keyboard", "organ", "electronic"]),
    "11-composition": ("Iteration 6 — composition refinements (whole piece)", ["keyboard", "woodwind", "electronic"]),
}


def table(head: list[str], rows: list[list], align: str | None = None) -> str:
    al = align or "l" * len(head)
    sep = "|" + "|".join({"l": "---", "r": "---:", "c": ":---:"}[a] for a in al) + "|"
    return "\n".join(["| " + " | ".join(head) + " |", sep] + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows])


def main():
    log = list(csv.DictReader((E / "log.csv").open(encoding="utf-8")))
    sweeps = list(csv.DictReader((E / "sweeps.csv").open(encoding="utf-8")))
    dec = json.loads((E / "decision.json").read_text(encoding="utf-8"))
    its = json.loads((E / "iterations.json").read_text(encoding="utf-8"))
    out = []
    w = out.append

    w("# Opus 2 — what was tried, measured and decided\n")
    w("Everything here was produced by the tools in `../tools/`. **No step involved listening.** Decisions rest on")
    w("signal measurements, symbolic checks of the score, music-theory reasoning and two models:\n")
    w("- *Audiobox Aesthetics* — a neural predictor of human ratings: PQ = production quality, CE = content enjoyment (1–10).")
    w("  It is noisy: differences below about ±0.05 were treated as no difference.")
    w("- an *AudioSet tagger* (Audio Spectrogram Transformer) — which of 527 everyday labels fit the audio. The columns")
    w("  below are the best score within a family of labels (e.g. \"singing\" = Singing, Choir, Opera, Vocal music …).\n")
    w("Files: `log.csv` (one row per pipeline run), `kept/` (immutable snapshots: score, engine, minified code, URL, WAV,")
    w("metrics), `sweeps.csv` + `sweeps/*.json` (all A/B variants and their exact patches), `decision.json`, `iterations.json`,")
    w("`reference/` (real recordings used as a measuring scale, with sources), `verification/` (data behind `output/statistics.txt`).\n")

    w("## 1. The measuring scale: real recordings on the same two models\n")
    rows = [[k, x["what"], x["PQ"], x["CE"], ", ".join(f"{l} {s}" for l, s in x["top"][:4])] for k, x in dec["anchors_real_recordings"].items() if x.get("PQ")]
    w(table(["anchor", "what", "PQ", "CE", "tagger: top labels"], rows, "llrrl"))
    w("\nSanity check of the tagger: the first project's piece is labelled Electronica, Trance music, Electronic music, Techno.\n")

    w("## 2. Two prototypes, one shared engine\n")
    pa, pb = dec["prototypes"]["classical"], dec["prototypes"]["vocal"]
    w(table(["prototype", "seconds", "minified B", "deflated B", "of v40-L", "PQ", "CE", "tagger: top labels"],
            [["A — classical: opening of an Allegro in G (fortepiano, then strings + flute)", pa["seconds"], pa["minified_bytes"], pa["deflate_bytes"],
              f"{pa['v40L_used_pct']} %", pa["PQ"], pa["CE"], ", ".join(f"{l} {s}" for l, s in pa["top_labels"][:4])],
             ["B — vocal: \"Jubilate – Alleluia – Amen\" for four-part choir, then soft strings", pb["seconds"], pb["minified_bytes"], pb["deflate_bytes"],
              f"{pb['v40L_used_pct']} %", pb["PQ"], pb["CE"], ", ".join(f"{l} {s}" for l, s in pb["top_labels"][:4])]], "lrrrrrrl"))
    w("\nBoth prototypes were built on the first, generic engine (fortepiano, pizzicato, strings, flute, soprano, choir) and")
    w("neither fitted one code at that stage. Each was debugged (no clipping, tuning verified, voice leading proof-read by")
    w("`lint_score.py`) and then frozen.\n")
    w("**Departure from the plan, stated plainly:** the plan allowed one calibration sweep per prototype. The classical")
    w("prototype got one (sweep 04). The voice needed three (sweeps 01–03, 20 variants) before it was recognised as")
    w("singing at all; that extra effort went to the direction that was *not* chosen, so it did not tilt the decision.\n")

    w("## 3. The decision\n")
    vx = dec["voice_experiments_on_the_vocal_prototype"]
    w(table(["the vocal prototype's music, bars 3–12", "PQ", "CE", "singing", "synthesizer", "tagger: top label"],
            [[k.replace("_", " "), x["PQ"], x["CE"], x["singing"], x["synth"], x["top"].split(";")[0]] for k, x in vx.items()], "lrrrrl"))
    c = dec["criteria"]
    w("\nThe rule, fixed before the prototypes existed: the vocal direction wins only if (a) the voice is heard as singing")
    w("rather than as an oscillator, (b) swapping the voices for instruments on the same music does not raise PQ or CE by")
    w("more than 0.10, and (c) the piece fits with the voice engine included.\n")
    a = c["a_heard_as_singing"]
    w(f"- (a) {a['verdict']}. Singing score: frozen prototype {a['frozen_prototype_singing']}, best variant {a['best_variant_singing']},")
    w(f"  plain-oscillator control {a['oscillator_control_singing']}, real choir recording {a['real_choir_singing']}"
      f" (midpoint {a['midpoint_control_to_real_choir']}). Soloists: soprano → {a['soloists']['soprano_top_label']}, tenor → {a['soloists']['tenor_top_label']}.")
    bb = c["b_voice_does_not_hurt"]
    w(f"- (b) {bb['verdict']}: PQ +{bb['PQ_gain_without_voices']}, CE +{bb['CE_gain_without_voices']} without the voices"
      f" (against the most choir-like variant: PQ +{bb['PQ_gain_vs_most_choir_like_variant']}, CE +{bb['CE_gain_vs_most_choir_like_variant']}).")
    w(f"- (c) {c['c_fits']['verdict']}.")
    w(f"\n**Decision: {dec['decision']}.** Why the voice falls short, as far as the measurements show: a formant synthesizer")
    w("at soprano pitch is nearly a pure tone with vibrato (the harmonics are too far apart to trace the formants), and a")
    w("choir only becomes recognisable when the singers are scattered so far in pitch that the result scores as poor quality.\n")

    b = json.loads((E / "verification" / "build.json").read_text(encoding="utf-8"))
    sc = json.loads((E / "verification" / "score.json").read_text(encoding="utf-8"))
    reps = json.loads((E / "verification" / "score-repeats.json").read_text(encoding="utf-8"))
    w("## 4. Making it fit\n")
    w(f"The classical prototype needed {pa['deflate_bytes']:,} compressed bytes for {pa['seconds']:.0f} seconds of music; the budget behind the")
    w(f"bootstrap is {b['payload_budget_bytes']:,}. For the chosen direction the engine was rewritten without the voice code and with a")
    w("fixed filter structure (sweep 05 checked that the removed sound features made no measurable difference). Measured on")
    w(f"the final build: engine + player with a one-note test score {b['engine_only_deflate_bytes']:,} bytes; the complete page")
    w(f"{b['deflate_bytes']:,} bytes — the {sc['bars']}-bar movement costs {b['score_cost_deflate_bytes']} bytes. The packed parts and how much they repeat:\n")
    w(table(["part", "characters", "deflated alone", "longest literal repeat", "where"],
            [[r["part"], r["chars"], r["deflated_alone"], r["longest_literal_repeat"], f"bar {r['first_at_bar']} again at bar {r['again_at_bar']}"] for r in reps], "rrrrl"))
    w("\nSequences, imitations and the transposed recapitulation become repeated text because notes are written as scale")
    w("steps from the previous note. Brotli (about 7 % smaller, Firefox ≥ 147 only) was measured and not needed.\n")

    w("## 5. Optimisation iterations (allowed: 6)\n")
    logd = {r["name"]: r for r in log}
    rows = []
    for it in its:
        r = logd.get(it["log"], {})
        rows.append([it["n"], it["what"], r.get("PQ", ""), r.get("CE", ""), r.get("deflate_bytes", ""), r.get("lufs", ""), it["verdict"]])
    w(table(["#", "what was tried", "PQ", "CE", "deflated B", "LUFS", "verdict"], rows, "llrrrrl"))
    w("")
    for it in its:
        if it.get("detail"):
            w(f"- **{it['n']}** — {it['detail']}")
    w("")

    w("## 6. All sweeps\n")
    for key in dict.fromkeys(r["sweep"] for r in sweeps):
        grp = [r for r in sweeps if r["sweep"] == key]
        base = next(r for r in grp if r["variant"] == "base")
        title, fams = SWEEP_TITLES.get(key, (key, ["keyboard", "electronic"]))
        w(f"**{title}** (`sweeps/{key}.json`)\n")
        rows = [[r["variant"], r["PQ"], r["CE"], f"{float(r['PQ']) - float(base['PQ']):+.2f}", f"{float(r['CE']) - float(base['CE']):+.2f}", r["lufs"]]
                + [r[f] for f in fams] + [r["top"].split(";")[0]] for r in grp]
        w(table(["variant", "PQ", "CE", "ΔPQ", "ΔCE", "LUFS"] + fams + ["top label"], rows, "lrrrrr" + "r" * len(fams) + "l"))
        w("")

    w("## 7. Run log (`log.csv`)\n")
    w(table(["id", "name", "minified", "deflated", "of v40-L", "s", "LUFS", "PQ", "CE", "kept", "note"],
            [[r["id"], r["name"], r["min_bytes"], r["deflate_bytes"], r["v40L_used_pct"], r["duration_s"], r["lufs"], r["PQ"], r["CE"], "✓" if r["kept"] else "", r["note"]]
             for r in log], "llrrrrrrrcl"))
    w("")
    (E / "README.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("experiments/README.md written,", len(out), "lines")


if __name__ == "__main__":
    main()
