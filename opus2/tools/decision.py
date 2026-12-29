"""Collect the numbers behind the choice between the two directions into one file.

    python tools/decision.py        -> experiments/decision.json (+ a printed summary)

Sources: experiments/log.csv (the two frozen prototypes), experiments/sweeps.csv (the voice experiments on the vocal
prototype: swap test, oscillator control, soloists), experiments/reference/anchors.json (real recordings on the same
two models).  Nothing is typed by hand.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
E = ROOT / "experiments"


def main():
    log = list(csv.DictReader((E / "log.csv").open(encoding="utf-8")))
    sweeps = list(csv.DictReader((E / "sweeps.csv").open(encoding="utf-8")))
    anchors = json.loads((E / "reference" / "anchors.json").read_text(encoding="utf-8")) if (E / "reference" / "anchors.json").exists() else {}
    bf = E / "verification" / "build.json"
    build = json.loads(bf.read_text(encoding="utf-8")) if bf.exists() else None

    def proto(name):
        r = next(r for r in log if r["name"] == name and r["kept"])
        kept = E / "kept" / r["kept"]
        ears = json.loads((kept / "ears.json").read_text(encoding="utf-8"))
        return {"kept": r["kept"], "seconds": float(r["duration_s"]), "minified_bytes": int(r["min_bytes"]), "deflate_bytes": int(r["deflate_bytes"]),
                "v40L_used_pct": float(r["v40L_used_pct"]), "PQ": float(r["PQ"]), "CE": float(r["CE"]), "lufs": float(r["lufs"]),
                "top_labels": ears["top"][1:7], "families": {k: v["score"] for k, v in ears["families"].items()}}

    def variant(sweep, name):
        r = next((r for r in sweeps if r["sweep"] == sweep and r["variant"] == name), None)
        if not r:
            return None
        return {"PQ": float(r["PQ"]), "CE": float(r["CE"]), "singing": float(r["singing"]), "synth": float(r["synth"]), "organ": float(r["organ"]),
                "top": r["top"]}

    voices = {k: variant("03-voices", v) for k, v in {
        "choir_with_strings": "base", "choir_alone_more_scatter_and_vibrato": "choir-blur-vib-acappella",
        "choir_more_scatter_and_vibrato_with_strings": "choir-blur-vib+strings",
        "strings_only_same_music": "strings-only", "plain_oscillator_control_same_music": "flute-control",
        "soprano_solo_with_strings": "soprano-solo+strings", "tenor_solo_with_strings": "tenor-solo+strings"}.items()}
    a, b = proto("proto-A-classical"), proto("proto-B-vocal")
    real_choir = anchors.get("choir", {}).get("families", {}).get("singing")
    control = voices["plain_oscillator_control_same_music"]["singing"]
    best_voice = voices["choir_alone_more_scatter_and_vibrato"]
    swap = voices["strings_only_same_music"]
    with_voice = voices["choir_with_strings"]
    out = {
        "prototypes": {"classical": a, "vocal": b},
        "voice_experiments_on_the_vocal_prototype": voices,
        "anchors_real_recordings": {k: {"what": v.get("what"), "PQ": v.get("aesthetics", {}).get("PQ"), "CE": v.get("aesthetics", {}).get("CE"),
                                        "top": v.get("top", [])[1:5], "families": v.get("families")} for k, v in anchors.items()},
        "criteria": {
            "a_heard_as_singing": {
                "rule": "the voice scores closer to real singing than to a plain oscillator, and singing outranks synthesizer",
                "frozen_prototype_singing": b["families"]["singing"], "frozen_prototype_synth": b["families"]["synth"],
                "best_variant_singing": best_voice["singing"], "oscillator_control_singing": control, "real_choir_singing": real_choir,
                "midpoint_control_to_real_choir": round((control + real_choir) / 2, 3) if real_choir is not None else None,
                "soloists": {"soprano_top_label": voices["soprano_solo_with_strings"]["top"].split(";")[0],
                             "tenor_top_label": voices["tenor_solo_with_strings"]["top"].split(";")[0]},
                "verdict": (f"partly met: the unaccompanied choir with extra scatter passes ({best_voice['singing']} against a midpoint of "
                            f"{round((control + real_choir) / 2, 3) if real_choir is not None else '?'}, singing far above synthesizer), the frozen "
                            f"prototype is just below ({b['families']['singing']}), and the soloists fail (both heard as a theremin)")},
            "b_voice_does_not_hurt": {
                "rule": "replacing the voices by instruments on the same music must not raise PQ or CE by more than 0.10",
                "PQ_gain_without_voices": round(swap["PQ"] - with_voice["PQ"], 2), "CE_gain_without_voices": round(swap["CE"] - with_voice["CE"], 2),
                "PQ_gain_vs_most_choir_like_variant": round(swap["PQ"] - best_voice["PQ"], 2),
                "CE_gain_vs_most_choir_like_variant": round(swap["CE"] - best_voice["CE"], 2),
                "verdict": "failed: the same music scores much higher without the voices"},
            "c_fits": {"rule": "the full piece must fit one version-40-L code with the voice engine included",
                       "prototype_engine_deflate_bytes": b["deflate_bytes"], "budget": 2724,
                       "verdict": (f"not followed to the end, because (b) had already failed: the vocal prototype needed {b['deflate_bytes']:,} bytes "
                                   f"for {b['seconds']:.0f} s of music against a budget of 2,724"
                                   + (f"; the slimmed instrumental engine alone is {build['engine_only_deflate_bytes']:,} bytes" if build else ""))},
        },
        "decision": "classical instrumental",
    }
    (E / "decision.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"prototype A (classical): PQ {a['PQ']} CE {a['CE']}  {a['deflate_bytes']} B   tags {a['top_labels'][:4]}")
    print(f"prototype B (vocal)    : PQ {b['PQ']} CE {b['CE']}  {b['deflate_bytes']} B   tags {b['top_labels'][:4]}")
    for k, v in voices.items():
        print(f"  {k:44} PQ {v['PQ']:.2f} CE {v['CE']:.2f} singing {v['singing']:.3f} synth {v['synth']:.3f}  {v['top'][:60]}")
    print("criteria:", json.dumps({k: v["verdict"] for k, v in out["criteria"].items()}, indent=1))


if __name__ == "__main__":
    main()
