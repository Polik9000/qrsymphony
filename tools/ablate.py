"""What does each musical feature cost in QR bytes — and what would have to go to fit error-correction level M?

    python tools/ablate.py [--score]      # --score also renders the variants and runs the aesthetics proxy

Every variant is the final source with one feature (or a set of features) removed by exact text patches,
then minified and zopfli-deflated like the real build.  Results: experiments/ablation.json / printed table.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import qrsym  # noqa: E402

P = {}

P["reverb"] = [
    ("""      const sendL = wideL * .6 + tone * .5 + clap * .25 + air * .8 + echoOutL * .5;
      const sendR = wideR * .6 + tone * .5 + clap * .25 + air * .8 + echoOutR * .5;
      let sum = 0, wetL = 0, wetR = 0;
      for (let j = 0; j < 8; j++) sum += tap[j] = line[j][i % REVERB[j]];
      for (let j = 0; j < 8; j++) {
        damp[j] += .4 * (tap[j] - sum / 4 - damp[j]);                     // Householder feedback + damping
        line[j][i % REVERB[j]] = damp[j] * .88 + (j & 1 ? sendR : sendL);
        j & 1 ? wetR += tap[j] : wetL += tap[j];
      }
""", ""),
    ("+ echoOutL + wetL * .2)", "+ echoOutL)"),
    ("+ echoOutR + wetR * .2)", "+ echoOutR)"),
    ("""  const REVERB = [733, 1019, 1361, 1657, 1973, 2281, 2609, 2887];         // delay-line lengths (samples), 15-60 ms
  const line = REVERB.map(n => new Float32Array(n)), damp = new Float64Array(8), tap = new Float64Array(8);
""", ""),
]
P["echo"] = [
    ("""      const e = i % (3 * T), echoOutL = echoL[e], echoOutR = echoR[e];   // dotted eighth
      echoL[e] = tone * .5 + bellL * .1 + echoOutR * .45; echoR[e] = bellR * .1 + echoOutL * .45;
""", "      const echoOutL = 0, echoOutR = 0;\n"),
    ("  const echoL = new Float32Array(3 * T), echoR = new Float32Array(3 * T); // dotted-eighth ping-pong delay\n", ""),
]
P["second voice"] = [
    ("""        if (leadGate) {
          let second = (lead & 63) - 2;                                   // second voice: the nearest chord note at least a third lower
          while ((second - root) % 7 % 2 || (second - root) % 7 > 4) second--;
          leadTarget = inc(lead & 63), harmTarget = inc(second), lead < 64 && (leadVib = 0, leadAmp *= .6);
        }
""", "        if (leadGate) leadTarget = inc(lead & 63), lead < 64 && (leadVib = 0, leadAmp *= .6);\n"),
    ("      leadInc += (leadTarget - leadInc) * .004; harmInc += (harmTarget - harmInc) * .004;", "      leadInc += (leadTarget - leadInc) * .004;"),
    ("lp2 = (lp2 + leadInc * vibrato * 1.004) % 1; lp3 = (lp3 + harmInc * vibrato) % 1;", "lp2 = (lp2 + leadInc * vibrato * 1.004) % 1;"),
    ("const lead = (tri(lp1) + .5 * tri(lp2) + (layers & HARMONY ? .6 * tri(lp3) : 0)) * leadAmp;", "const lead = (tri(lp1) + .5 * tri(lp2)) * leadAmp;"),
    ("harmInc = 0, harmTarget = 0, ", ""),
    (", lp3 = 0;", ";"),
]
P["build-ups (riser, snare roll, glitch, kick drop)"] = [
    ("        const building = layers & BUILD && barInSection > 5;\n", ""),
    ("if (layers & KICK && q % 4 == 0 && !(building && barInSection == 7 && q > 4)) kickEnv", "if (layers & KICK && q % 4 == 0) kickEnv"),
    ("""        if (layers & CLAP && (q % 8 == 4 || barInSection == 7 && q > 12) || building && barInSection == 7)   // back-beat, fill into the next section,
          clapEnv = building ? .2 + q / 26 : 1, clapAge = 0;                                                  // snare roll during a build
""", "        if (layers & CLAP && (q % 8 == 4 || barInSection == 7 && q > 12)) clapEnv = 1, clapAge = 0;\n"),
    ("        rise = building ? ((step & 127) - 96) / 32 : 0;\n", ""),
    ("""      lowpass(6, white * rise * rise, .03 + rise * .5, .35);
      const riser = band[6];                                              // noise sweep before a drop
""", ""),
    ("""      const glitch = rise > .5 ? ((i >> 3) * (i >> 8 | i >> 11) & 63) / 64 - .5 : 0;   // a classic integer bytebeat, last bar of a build
      const air = hiss * crashEnv * .4 + riser * .12 + glitch * .15;      // crash, riser, glitch
""", "      const air = hiss * crashEnv * .4;\n"),
    ("crashEnv = 0, rise = 0;", "crashEnv = 0;"),
]
P["bell doubling in the last finale"] = [
    ("const ring = layers & BELL ? bell : section == 7 && leadGate ? lead : -1;", "const ring = layers & BELL ? bell : -1;"),
]
P["pad filter wobble"] = [(" + .4 * sin(step / 9)", "")]
P["bass approach notes + octave bounce"] = [
    ("""        const next = CHORDS.charCodeAt(min(b + 1, 71)) % 16;
""", ""),
    ("""          bassInc = inc(q > 14 ? (next < 4 ? next + 6 : next - 1)         // last sixteenth: step up into the next root;
            : (root < 4 ? root + 7 : root) + (q % 8 == 7 || section > 3 && q % 4 == 2 ? 7 : 0)), bassEnv = bassCut = 1;   // octave bounce from the lift on
""", "          bassInc = inc(root < 4 ? root + 7 : root), bassEnv = bassCut = 1;\n"),
]
P["tab title"] = [("document.title = 'QR Symphony';\n", "")]
P["arpeggio entering in the prelude"] = [("layers = (LAYERS[section] | (b > 3 && b < 8 && ARP)) & SOLO;", "layers = LAYERS[section] & SOLO;")]
P["uneven hi-hat ticks"] = [(".3 + .2 * abs(noise())", ".4")]
P["ritardando"] = [("        if (step > 1119) tempo *= .98;                                    // coda: ritardando over the last two bars\n", "")]
P["theme pickup notes"] = [("  '.w.w.w.s' + 'c2d2',                                            // groove: silent, then two pickup notes (F G) into the theme\n", "  ,\n")]
P["breakdown melody (bell)"] = [
    ("  'e3h3ja' + 'j8k4j4' + 'd3g3ia' + 'i8j4i4' + 'c3f3ha' + 'h8i4h4' + 'b3e3ga' + 'g8i4l4',   // breakdown\n", "  ,\n"),
]
P["coda melody (bell)"] = [
    ("  M2 + M4 + M1 + 'hg' + 'j6h6f4' + 'k6i6g4' + 'e4h4j4l4' + 'og',  // coda\n", "  ,\n"),
]
P["stop / replay (play once only)"] = [
    ("  if (audio) { audio.close(); audio = 0; show('▶ PLAY'); return; }      // second click: stop\n", "  if (audio) return;\n"),
    ("++bar < BARS ? setTimeout(pumpAudio) : source.onended = () => ctx == audio && onclick();   // the end: back to PLAY", "++bar < BARS && setTimeout(pumpAudio);"),
    ("    if (ctx != audio) return;                                             // stopped meanwhile\n", ""),
]

COMBOS = {
    "M-fit attempt 1: no reverb, 2nd voice, build-ups, doubling, wobble, bass motion, title, prelude arp, uneven hats, ritardando, pickup":
        ["reverb", "second voice", "build-ups (riser, snare roll, glitch, kick drop)", "bell doubling in the last finale", "pad filter wobble",
         "bass approach notes + octave bounce", "tab title", "arpeggio entering in the prelude", "uneven hi-hat ticks", "ritardando", "theme pickup notes"],
    "M-fit attempt 2: attempt 1 + no echo":
        ["reverb", "echo", "second voice", "build-ups (riser, snare roll, glitch, kick drop)", "bell doubling in the last finale", "pad filter wobble",
         "bass approach notes + octave bounce", "tab title", "arpeggio entering in the prelude", "uneven hi-hat ticks", "ritardando", "theme pickup notes"],
    "M-fit attempt 3: attempt 2 + no breakdown/coda melodies + no stop/replay":
        ["reverb", "echo", "second voice", "build-ups (riser, snare roll, glitch, kick drop)", "bell doubling in the last finale", "pad filter wobble",
         "bass approach notes + octave bounce", "tab title", "arpeggio entering in the prelude", "uneven hi-hat ticks", "ritardando", "theme pickup notes",
         "breakdown melody (bell)", "coda melody (bell)", "stop / replay (play once only)"],
}


def apply(code: str, names: list[str]) -> str:
    for n in names:
        for old, new in P[n]:
            assert code.count(old) == 1, f"{n}: patch target occurs {code.count(old)} times: {old[:60]!r}"
            code = code.replace(old, new)
    return code


def size(code: str, tag: str) -> tuple[int, int, Path]:
    work = ROOT / "experiments" / "tmp" / "ablate"
    work.mkdir(parents=True, exist_ok=True)
    src, out = work / f"{tag}.js", work / f"{tag}.min.js"
    src.write_text(code, encoding="utf-8")
    subprocess.run(["node", str(ROOT / "tools" / "build.mjs"), str(src), "--out", str(out)], check=True, capture_output=True, cwd=ROOT)
    m = out.read_bytes()
    return len(m), len(qrsym.best_deflate(m, 60)), src


def main():
    base = (ROOT / "src" / "song.js").read_text(encoding="utf-8")
    bm, bd, bsrc = size(base, "base")
    cap_l, cap_m = qrsym.max_payload_bytes("loop", "L"), qrsym.max_payload_bytes("loop", "M")
    rows = [{"variant": "FINAL (nothing removed)", "min": bm, "deflate": bd, "saved": 0, "fits_M": bd <= cap_m, "src": str(bsrc)}]
    for i, name in enumerate(P):
        m, d, src = size(apply(base, [name]), f"f{i:02d}")
        rows.append({"variant": "without " + name, "min": m, "deflate": d, "saved": bd - d, "fits_M": d <= cap_m, "src": str(src)})
    for i, (name, parts) in enumerate(COMBOS.items()):
        m, d, src = size(apply(base, parts), f"combo{i}")
        rows.append({"variant": name, "min": m, "deflate": d, "saved": bd - d, "fits_M": d <= cap_m, "src": str(src)})
    if "--score" in sys.argv:
        import aesthetics
        targets = [r for r in rows if r["variant"].startswith(("FINAL", "M-fit"))]
        wavs = []
        for r in targets:
            wav = Path(r["src"]).with_suffix(".wav")
            subprocess.run(["node", str(ROOT / "tools" / "render.mjs"), r["src"], "--out", str(wav), "--quiet"], check=True, cwd=ROOT)
            wavs.append(str(wav))
        sc = aesthetics.score(wavs)
        for r, w in zip(targets, wavs):
            r["PQ"], r["CE"] = sc[w]["mean"]["PQ"], sc[w]["mean"]["CE"]
    for r in rows:
        r.pop("src")
    out = {"capacity_deflate_bytes": {"v40-L": cap_l, "v40-M": cap_m}, "rows": rows}
    (ROOT / "experiments" / "ablation.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"deflate budget behind the 'loop' bootstrap: v40-L {cap_l} B, v40-M {cap_m} B")
    print(f"{'variant':118} {'min':>5} {'defl':>5} {'saved':>6} {'fits M':>7} {'PQ':>6} {'CE':>6}")
    for r in rows:
        print(f"{r['variant'][:118]:118} {r['min']:5} {r['deflate']:5} {r['saved']:6} {str(r['fits_M']):>7} {r.get('PQ', ''):>6} {r.get('CE', ''):>6}")


if __name__ == "__main__":
    main()
