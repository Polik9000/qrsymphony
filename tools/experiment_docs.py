"""Write experiments/README.md: the record of what was tried, with every table generated from the logged data.

    python tools/experiment_docs.py
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
E = ROOT / "experiments"


def table(head: list[str], rows: list[list], align: str | None = None) -> str:
    al = align or "l" * len(head)
    sep = "|" + "|".join({"l": "---", "r": "---:", "c": ":---:"}[a] for a in al) + "|"
    return "\n".join(["| " + " | ".join(head) + " |", sep] + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows])


def main():
    log = list(csv.DictReader((E / "log.csv").open(encoding="utf-8")))
    sweeps = list(csv.DictReader((E / "sweeps.csv").open(encoding="utf-8"))) if (E / "sweeps.csv").exists() else []
    abl = json.loads((E / "ablation.json").read_text(encoding="utf-8"))
    rev = json.loads((E / "reverb.json").read_text(encoding="utf-8"))
    opt = json.loads((E / "minifier.json").read_text(encoding="utf-8")) if (E / "minifier.json").exists() else None
    out = []
    w = out.append

    w("# Experiments — what was tried, measured and decided\n")
    w("Everything here was produced by the tools in `../tools/`. **No step involved listening**: decisions rest on signal")
    w("measurements, music-theory reasoning, and — where marked *proxy* — the Audiobox-Aesthetics model, a neural predictor of")
    w("human quality ratings (PQ = production quality, CE = content enjoyment, scale 1–10). The proxy is noisy: differences")
    w("below about ±0.05 were treated as no difference.\n")
    w("Files: `log.csv` (one row per pipeline run), `kept/` (immutable snapshots: source, minified code, URL, WAV, metrics,")
    w("spectrogram), `sweeps.csv` (all A/B variants), `benchmarks.md`, `ablation.json`, `reverb.json`, `minifier.json`,")
    w("`environment.md`, `verification/` (data behind `output/statistics.txt`).\n")

    # ---------------------------------------------------------------- Phase A
    w("## Phase A — environment and delivery chain\n")
    w("See `environment.md`. A 2-second beep was pushed through the whole chain first (`000-skeleton/`): JavaScript → zopfli →")
    w("digits → URL → QR → decoders → real Firefox → running audio. Findings that shaped the design:\n")
    w("- `<body onload>` is a *window* event handler: neither the element nor the document is on its scope chain, so a bare")
    w("  `innerText` is undefined there. An `<svg onload>` handler has the element in scope, fires after its children are parsed,")
    w("  and SVG text content is not rendered — shorter, and no digits flash on screen.")
    w("- The integer must be packed **big-endian**: a DEFLATE stream may end in a 0x00 byte, which little-endian packing drops.")
    w("- A top-level `data:` page is not a secure context: `AudioWorklet` does not exist there. `AudioBuffer` playback does.")
    w("- Firefox needs 0.3–1.1 s to open the audio device; forcing `sampleRate: 48000` costs nothing extra.")
    w("- `DecompressionStream` formats: Firefox 155/160 accept `deflate-raw` and `brotli` (not `zstd`); Chromium 153 only the deflate family.\n")

    # ---------------------------------------------------------------- Phase B
    w("## Phase B — three genuinely different prototypes\n")
    protos = [r for r in log if r["name"].startswith("proto-")]
    desc = {"proto-A-chiptune": ("A. melodic chiptune (C major, 150 BPM)", "2 band-limited pulse voices, triangle bass, noise drums"),
            "proto-B-softsynth": ("B. melodic electronic softsynth (D minor, 125 BPM)", "pad, pluck arpeggio, bass, lead, FM bell, drums, echo, reverb"),
            "proto-C-bytebeat": ("C. classic integer bytebeat (8 kHz, 8 bit)", "one integer formula of t, no state")}
    rows = []
    for r in sorted(protos, key=lambda r: r["name"]):
        d = desc.get(r["name"], (r["name"], ""))
        rows.append([d[0], d[1], r["min_bytes"], r["deflate_bytes"], f"{r['v40L_used_pct']} %", r["duration_s"], r["lufs"], r["crest_db"], r["PQ"], r["CE"]])
    w(table(["Prototype", "Engine", "minified B", "deflated B", "of v40-L", "seconds", "LUFS", "crest dB", "PQ *proxy*", "CE *proxy*"], rows, "llrrrrrrrr"))
    w("")
    w("Checklist of the brief (motif, harmony, bass, rhythm, layers, transitions, development, beginning/ending, structure):")
    w("B covers all nine; A covers motif/harmony/bass/rhythm/structure but has no transitions or timbral development; C has")
    w("rhythm and a note pattern but no harmonic progression, no form and a crest factor of 5.5 dB (a square-ish wall).")
    w("**Decision: B.** It scored highest on both proxies *and* already fitted one QR code as a complete 2½-minute piece.")
    w("A real bytebeat formula survives inside the final piece as the glitch texture of the two build-ups.\n")

    # ---------------------------------------------------------------- Phase C
    w("## Phase C — optimisation\n")
    w("### Mix by numbers\n")
    w("`tools/stems.py` renders every layer alone through the real engine and tabulates RMS/peak per section. The first draft")
    w("measured −6 LUFS with the lead at −10 dBFS RMS and arpeggio peaks at −0.4 dBFS: everything was slamming the soft-clipper.")
    w("Levels were then set against explicit targets (kick loudest, bass ≈ −20, pad ≈ −21, arpeggio ≈ −25, lead −18…−15 dBFS RMS).\n")
    w("### Parameter and timbre sweeps (*proxy* + metrics)\n")
    names = {"01-mix": "Mix levels (saw lead still in place)", "02-layers": "Layer ablation — which layers help?", "03-lead": "Lead timbre, round 1",
             "04-lead2": "Lead timbre, round 2", "05-timbres": "Other layers and master drive (triangle lead in place)", "06-arrangement": "Arrangement additions"}
    for key in dict.fromkeys(r["sweep"] for r in sweeps):
        grp = [r for r in sweeps if r["sweep"] == key]
        base = next(r for r in grp if r["variant"] == "base")
        rows = [[r["variant"], r["PQ"], r["CE"], f"{float(r['PQ']) - float(base['PQ']):+.2f}", f"{float(r['CE']) - float(base['CE']):+.2f}", r["lufs"], r["tilt"]] for r in grp]
        w(f"**{names.get(key, key)}** (`sweeps/{key}.json`)\n")
        w(table(["variant", "PQ", "CE", "ΔPQ", "ΔCE", "LUFS", "tilt dB/oct"], rows, "lrrrrrr"))
        w("")
    w("Reading: removing the **lead** was the only ablation that *raised* the scores (+0.20 PQ, +0.37 CE) — the triple-saw lead was")
    w("hurting. Triangle waves recovered all of it with the melody fully present (base went from 8.11 / 6.81 to 8.32 / 7.17);")
    w("adding saws back lost it again. Every other layer helps (removing drums −0.33 CE, arpeggio −0.21, bass −0.19).")
    w("All remaining mix and arrangement variants are within noise, so those were decided by craft, not by the proxy.\n")
    w("### Reverb design (`tools/reverb_analysis.py`)\n")
    w(table(["design", "RT60 s", "RT60 250 Hz / 1 k / 4 k / 8 k", "echo density 50 / 150 / 400 ms", "ripple dB", "L/R corr."],
            [[r["design"], r["RT60_s"], f"{r['RT60_250Hz']} / {r['RT60_1kHz']} / {r['RT60_4kHz']} / {r['RT60_8kHz']}",
              f"{r['echo_density_50ms']} / {r['echo_density_150ms']} / {r['echo_density_400ms']}", r["response_ripple_dB"], r["LR_correlation"]] for r in rev], "lrrrrr"))
    w("\nEcho density 1.0 = as dense as Gaussian noise. Shorter lines give a much smoother tail at the same code size.\n")
    w("### Pitch verification (`tools/pitchcheck.py`)\n")
    w("An independent Python decoder derives every expected note from the tune strings; the lead and bell are rendered dry and")
    w("each note's fundamental is measured by autocorrelation. Final result in `verification/pitchcheck.json`.")
    w("(A first chroma-based check read the key a fifth too high — third harmonics of sawtooths — and was replaced by this.)\n")
    if opt:
        w("### Minifier comparison (`tools/optimize.mjs`) — scored after zopfli, not before\n")
        w(table(["minifier", "minified B", "deflated B"], [[r["name"], r["min"], r["deflate"]] for r in opt["results"]], "lrr"))
        n = opt["naming"]
        best_plain = min(r["deflate"] for r in opt["results"])
        w(f"\nDeflate-aware identifier naming (random search over orderings of terser's name alphabet, on the winning pipeline):")
        w(f"zlib-9 proxy {n['proxyBefore']} → {n['proxyAfter']}, zopfli {best_plain} → {n['deflate']} ({best_plain - n['deflate']:+d} B saved,")
        w(f"{100 * (best_plain - n['deflate']) / best_plain:.1f} %). Too small and too fragile (the order must be re-searched after every edit) to adopt —")
        w("**not used**. Chosen build: esbuild → terser with default naming.\n")
    w("### What each feature costs, and the error-correction decision (`tools/ablate.py`)\n")
    cap = abl["capacity_deflate_bytes"]
    w(f"Compressed-code budget behind the bootstrap: **{cap['v40-L']} B at level L, {cap['v40-M']} B at level M**.\n")
    w(table(["variant", "minified B", "deflated B", "saved B", "fits M", "PQ", "CE"],
            [[r["variant"], r["min"], r["deflate"], r["saved"], "yes" if r["fits_M"] else "no", r.get("PQ", ""), r.get("CE", "")] for r in abl["rows"]], "lrrrcrr"))
    w("\nOnly the third reduction fits level M — a piece without reverb, echo, second voice, build-ups, bass movement,")
    w("breakdown and coda melodies, ritardando or a stop button. **Decision: level L.**\n")
    w("### Compression and encoding\n")
    w("See `benchmarks.md`: nine strategies compared on the complete URL in QR bits. Only decimal digits in a numeric segment fit.\n")

    # ---------------------------------------------------------------- log
    w("## Run log (`log.csv`)\n")
    w(table(["id", "name", "minified", "deflated", "of v40-L", "s", "LUFS", "PQ", "CE", "kept", "note"],
            [[r["id"], r["name"], r["min_bytes"], r["deflate_bytes"], r["v40L_used_pct"], r["duration_s"], r["lufs"], r["PQ"], r["CE"], "✓" if r["kept"] else "", r["note"]] for r in log],
            "llrrrrrrrcl"))
    w("")
    (E / "README.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("experiments/README.md written,", len(out), "lines")


if __name__ == "__main__":
    main()
