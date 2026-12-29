# Experiments — what was tried, measured and decided

Everything here was produced by the tools in `../tools/`. **No step involved listening**: decisions rest on signal
measurements, music-theory reasoning, and — where marked *proxy* — the Audiobox-Aesthetics model, a neural predictor of
human quality ratings (PQ = production quality, CE = content enjoyment, scale 1–10). The proxy is noisy: differences
below about ±0.05 were treated as no difference.

Files: `log.csv` (one row per pipeline run), `kept/` (immutable snapshots: source, minified code, URL, WAV, metrics,
spectrogram), `sweeps.csv` (all A/B variants), `benchmarks.md`, `ablation.json`, `reverb.json`, `minifier.json`,
`environment.md`, `verification/` (data behind `output/statistics.txt`).

## Phase A — environment and delivery chain

See `environment.md`. A 2-second beep was pushed through the whole chain first (`000-skeleton/`): JavaScript → zopfli →
digits → URL → QR → decoders → real Firefox → running audio. Findings that shaped the design:

- `<body onload>` is a *window* event handler: neither the element nor the document is on its scope chain, so a bare
  `innerText` is undefined there. An `<svg onload>` handler has the element in scope, fires after its children are parsed,
  and SVG text content is not rendered — shorter, and no digits flash on screen.
- The integer must be packed **big-endian**: a DEFLATE stream may end in a 0x00 byte, which little-endian packing drops.
- A top-level `data:` page is not a secure context: `AudioWorklet` does not exist there. `AudioBuffer` playback does.
- Firefox needs 0.3–1.1 s to open the audio device; forcing `sampleRate: 48000` costs nothing extra.
- `DecompressionStream` formats: Firefox 155/160 accept `deflate-raw` and `brotli` (not `zstd`); Chromium 153 only the deflate family.

## Phase B — three genuinely different prototypes

| Prototype | Engine | minified B | deflated B | of v40-L | seconds | LUFS | crest dB | PQ *proxy* | CE *proxy* |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A. melodic chiptune (C major, 150 BPM) | 2 band-limited pulse voices, triangle bass, noise drums | 2007 | 1271 | 50.65 % | 40.0 | -11.39 | 13.48 | 7.783 | 6.081 |
| B. melodic electronic softsynth (D minor, 125 BPM) | pad, pluck arpeggio, bass, lead, FM bell, drums, echo, reverb | 4459 | 2540 | 93.72 % | 144.0 | -10.73 | 11.6 | 8.074 | 6.923 |
| C. classic integer bytebeat (8 kHz, 8 bit) | one integer formula of t, no state | 935 | 597 | 27.77 % | 42.0 | -9.36 | 5.52 | 7.397 | 4.701 |

Checklist of the brief (motif, harmony, bass, rhythm, layers, transitions, development, beginning/ending, structure):
B covers all nine; A covers motif/harmony/bass/rhythm/structure but has no transitions or timbral development; C has
rhythm and a note pattern but no harmonic progression, no form and a crest factor of 5.5 dB (a square-ish wall).
**Decision: B.** It scored highest on both proxies *and* already fitted one QR code as a complete 2½-minute piece.
A real bytebeat formula survives inside the final piece as the glitch texture of the two build-ups.

## Phase C — optimisation

### Mix by numbers

`tools/stems.py` renders every layer alone through the real engine and tabulates RMS/peak per section. The first draft
measured −6 LUFS with the lead at −10 dBFS RMS and arpeggio peaks at −0.4 dBFS: everything was slamming the soft-clipper.
Levels were then set against explicit targets (kick loudest, bass ≈ −20, pad ≈ −21, arpeggio ≈ −25, lead −18…−15 dBFS RMS).

### Parameter and timbre sweeps (*proxy* + metrics)

**Mix levels (saw lead still in place)** (`sweeps/01-mix.json`)

| variant | PQ | CE | ΔPQ | ΔCE | LUFS | tilt dB/oct |
|---|---:|---:|---:|---:|---:|---:|
| base | 8.108 | 6.814 | +0.00 | +0.00 | -10.64 | -1.58 |
| reverb-wet-.12 | 8.123 | 6.774 | +0.01 | -0.04 | -10.84 | -1.59 |
| reverb-wet-.3 | 8.068 | 6.848 | -0.04 | +0.03 | -10.31 | -1.56 |
| lead-darker | 8.144 | 6.858 | +0.04 | +0.04 | -10.59 | -1.7 |
| lead-brighter | 8.076 | 6.775 | -0.03 | -0.04 | -10.67 | -1.6 |
| kick-softer | 8.105 | 6.827 | -0.00 | +0.01 | -11.18 | -1.37 |
| hats-louder | 8.151 | 6.855 | +0.04 | +0.04 | -10.41 | -1.37 |
| pad-louder | 8.063 | 6.802 | -0.04 | -0.01 | -10.0 | -1.68 |
| lead-quieter | 8.168 | 6.956 | +0.06 | +0.14 | -11.17 | -1.92 |
| no-sidechain | 8.074 | 6.74 | -0.03 | -0.07 | -10.26 | -1.45 |
| echo-less | 8.131 | 6.824 | +0.02 | +0.01 | -10.83 | -1.64 |

**Layer ablation — which layers help?** (`sweeps/02-layers.json`)

| variant | PQ | CE | ΔPQ | ΔCE | LUFS | tilt dB/oct |
|---|---:|---:|---:|---:|---:|---:|
| base | 8.108 | 6.814 | +0.00 | +0.00 | -10.64 | -1.58 |
| no-lead(+harm) | 8.306 | 7.179 | +0.20 | +0.37 | -11.66 | -2.34 |
| no-arp | 8.001 | 6.601 | -0.11 | -0.21 | -10.84 | -1.59 |
| no-pad | 8.152 | 6.705 | +0.04 | -0.11 | -11.2 | -1.47 |
| no-bell | 8.042 | 6.822 | -0.07 | +0.01 | -10.72 | -1.7 |
| no-drums | 7.979 | 6.479 | -0.13 | -0.33 | -11.97 | -0.89 |
| no-bass | 8.103 | 6.622 | -0.01 | -0.19 | -11.04 | -1.21 |
| no-harmony | 8.113 | 6.817 | +0.00 | +0.00 | -10.7 | -1.62 |
| no-clap | 8.095 | 6.756 | -0.01 | -0.06 | -10.66 | -1.6 |
| no-reverb | 8.125 | 6.728 | +0.02 | -0.09 | -11.0 | -1.59 |
| no-fx | 8.142 | 6.706 | +0.03 | -0.11 | -11.24 | -1.66 |

**Lead timbre, round 1** (`sweeps/03-lead.json`)

| variant | PQ | CE | ΔPQ | ΔCE | LUFS | tilt dB/oct |
|---|---:|---:|---:|---:|---:|---:|
| base | 8.108 | 6.814 | +0.00 | +0.00 | -10.64 | -1.58 |
| saws-dark-quiet | 8.2 | 7.011 | +0.09 | +0.20 | -11.14 | -2.06 |
| saws-quiet-6dB | 8.206 | 7.044 | +0.10 | +0.23 | -11.37 | -2.07 |
| fm-mellow | 8.167 | 6.943 | +0.06 | +0.13 | -10.45 | -1.81 |
| fm-mellow-quiet | 8.227 | 7.075 | +0.12 | +0.26 | -11.07 | -2.02 |
| sine | 8.257 | 6.99 | +0.15 | +0.18 | -10.03 | -2.22 |
| pulse | 8.171 | 6.925 | +0.06 | +0.11 | -9.55 | -1.29 |
| pulse-dark | 8.236 | 6.957 | +0.13 | +0.14 | -9.43 | -1.66 |
| one-saw-dark | 8.087 | 6.791 | -0.02 | -0.02 | -10.0 | -1.79 |
| triangle | 8.289 | 7.067 | +0.18 | +0.25 | -10.08 | -2.18 |
| saws-more-fx | 8.145 | 6.974 | +0.04 | +0.16 | -11.02 | -1.9 |

**Lead timbre, round 2** (`sweeps/04-lead2.json`)

| variant | PQ | CE | ΔPQ | ΔCE | LUFS | tilt dB/oct |
|---|---:|---:|---:|---:|---:|---:|
| base | 8.108 | 6.814 | +0.00 | +0.00 | -10.64 | -1.58 |
| tri | 8.289 | 7.067 | +0.18 | +0.25 | -10.08 | -2.18 |
| tri-3dB | 8.297 | 7.13 | +0.19 | +0.32 | -10.74 | -2.21 |
| tri-6dB | 8.3 | 7.169 | +0.19 | +0.35 | -11.13 | -2.23 |
| tri+saw*bright | 8.087 | 6.85 | -0.02 | +0.04 | -10.16 | -1.87 |
| fm-bright-driven | 8.164 | 6.958 | +0.06 | +0.14 | -10.39 | -1.72 |
| fm-fifth | 8.25 | 6.976 | +0.14 | +0.16 | -9.42 | -1.79 |
| tri-octave-layer | 8.249 | 7.077 | +0.14 | +0.26 | -10.36 | -2.12 |
| tri-softclip | 8.281 | 7.003 | +0.17 | +0.19 | -9.6 | -2.23 |

**Other layers and master drive (triangle lead in place)** (`sweeps/05-timbres.json`)

| variant | PQ | CE | ΔPQ | ΔCE | LUFS | tilt dB/oct |
|---|---:|---:|---:|---:|---:|---:|
| base | 8.322 | 7.171 | +0.00 | +0.00 | -10.8 | -2.31 |
| arp-tri | 8.309 | 7.134 | -0.01 | -0.04 | -10.16 | -2.53 |
| arp-darker | 8.296 | 7.135 | -0.03 | -0.04 | -10.8 | -2.38 |
| arp-brighter | 8.333 | 7.19 | +0.01 | +0.02 | -10.79 | -2.24 |
| arp-louder | 8.351 | 7.203 | +0.03 | +0.03 | -10.51 | -2.25 |
| pad-darker | 8.358 | 7.184 | +0.04 | +0.01 | -10.82 | -2.36 |
| pad-brighter | 8.292 | 7.173 | -0.03 | +0.00 | -10.79 | -2.29 |
| pad-quieter | 8.363 | 7.163 | +0.04 | -0.01 | -11.15 | -2.27 |
| bass-louder | 8.312 | 7.172 | -0.01 | +0.00 | -10.45 | -2.54 |
| bass-brighter | 8.273 | 7.121 | -0.05 | -0.05 | -10.73 | -2.29 |
| kick-louder | 8.319 | 7.143 | -0.00 | -0.03 | -10.23 | -2.49 |
| hats-1.0 | 8.329 | 7.171 | +0.01 | +0.00 | -10.62 | -2.03 |
| clap-louder | 8.318 | 7.178 | -0.00 | +0.01 | -10.76 | -2.25 |
| drive-1.3 | 8.299 | 7.122 | -0.02 | -0.05 | -8.89 | -2.27 |
| drive-0.8 | 8.337 | 7.205 | +0.02 | +0.03 | -12.51 | -2.33 |

**Arrangement additions** (`sweeps/06-arrangement.json`)

| variant | PQ | CE | ΔPQ | ΔCE | LUFS | tilt dB/oct |
|---|---:|---:|---:|---:|---:|---:|
| base | 8.338 | 7.18 | +0.00 | +0.00 | -10.47 | -1.94 |
| fills | 8.336 | 7.182 | -0.00 | +0.00 | -10.46 | -1.94 |
| bell-doubles-lead-finale2 | 8.339 | 7.167 | +0.00 | -0.01 | -10.34 | -1.87 |
| bell-doubles-lead-finale1+2 | 8.344 | 7.17 | +0.01 | -0.01 | -10.23 | -1.81 |
| pad-lfo | 8.34 | 7.2 | +0.00 | +0.02 | -10.47 | -1.94 |
| chime-per-bar-finale | 8.343 | 7.188 | +0.01 | +0.01 | -10.37 | -1.9 |
| glitch-fill | 8.34 | 7.187 | +0.00 | +0.01 | -10.46 | -1.94 |
| all-three | 8.339 | 7.187 | +0.00 | +0.01 | -10.33 | -1.87 |
| lead-octave-up-finale2 | 8.329 | 7.17 | -0.01 | -0.01 | -10.46 | -1.93 |
| arp-in-prelude-2nd-half | 8.338 | 7.212 | +0.00 | +0.03 | -10.42 | -1.94 |

Reading: removing the **lead** was the only ablation that *raised* the scores (+0.20 PQ, +0.37 CE) — the triple-saw lead was
hurting. Triangle waves recovered all of it with the melody fully present (base went from 8.11 / 6.81 to 8.32 / 7.17);
adding saws back lost it again. Every other layer helps (removing drums −0.33 CE, arpeggio −0.21, bass −0.19).
All remaining mix and arrangement variants are within noise, so those were decided by craft, not by the proxy.

### Reverb design (`tools/reverb_analysis.py`)

| design | RT60 s | RT60 250 Hz / 1 k / 4 k / 8 k | echo density 50 / 150 / 400 ms | ripple dB | L/R corr. |
|---|---:|---:|---:|---:|---:|
| first design: 30-82 ms lines | 2.09 | 2.53 / 2.07 / 1.06 / 0.59 | 0.03 / 0.45 / 0.56 | 6.1 | 0.11 |
| FINAL: 15-60 ms lines, feedback .88 | 1.78 | 2.05 / 1.75 / 0.82 / 0.45 | 0.13 / 0.64 / 0.9 | 6.2 | 0.15 |

Echo density 1.0 = as dense as Gaussian noise. Shorter lines give a much smoother tail at the same code size.

### Pitch verification (`tools/pitchcheck.py`)

An independent Python decoder derives every expected note from the tune strings; the lead and bell are rendered dry and
each note's fundamental is measured by autocorrelation. Final result in `verification/pitchcheck.json`.
(A first chroma-based check read the key a fifth too high — third harmonics of sawtooths — and was replaced by this.)

### Minifier comparison (`tools/optimize.mjs`) — scored after zopfli, not before

| minifier | minified B | deflated B |
|---|---:|---:|
| terser (project default) | 4570 | 2646 |
| terser, no function inlining | 4574 | 2647 |
| terser, no reduce_vars | 4687 | 2701 |
| terser, no sequences/join_vars | 4808 | 2694 |
| terser, no collapse_vars | 4582 | 2650 |
| terser, compress off (mangle only) | 5058 | 2781 |
| terser, passes=1 | 4570 | 2646 |
| esbuild | 5025 | 2872 |
| esbuild -> terser | 4569 | 2642 |

Deflate-aware identifier naming (random search over orderings of terser's name alphabet, on the winning pipeline):
zlib-9 proxy 2734 → 2725, zopfli 2642 → 2636 (+6 B saved,
0.2 %). Too small and too fragile (the order must be re-searched after every edit) to adopt —
**not used**. Chosen build: esbuild → terser with default naming.

### What each feature costs, and the error-correction decision (`tools/ablate.py`)

Compressed-code budget behind the bootstrap: **2724 B at level L, 2104 B at level M**.

| variant | minified B | deflated B | saved B | fits M | PQ | CE |
|---|---:|---:|---:|:---:|---:|---:|
| FINAL (nothing removed) | 4569 | 2642 | 0 | no | 8.314 | 7.179 |
| without reverb | 4179 | 2479 | 163 | no |  |  |
| without echo | 4442 | 2589 | 53 | no |  |  |
| without second voice | 4442 | 2565 | 77 | no |  |  |
| without build-ups (riser, snare roll, glitch, kick drop) | 4389 | 2535 | 107 | no |  |  |
| without bell doubling in the last finale | 4559 | 2630 | 12 | no |  |  |
| without pad filter wobble | 4559 | 2624 | 18 | no |  |  |
| without bass approach notes + octave bounce | 4480 | 2599 | 43 | no |  |  |
| without tab title | 4540 | 2622 | 20 | no |  |  |
| without arpeggio entering in the prelude | 4552 | 2625 | 17 | no |  |  |
| without uneven hi-hat ticks | 4554 | 2626 | 16 | no |  |  |
| without ritardando | 4552 | 2627 | 15 | no |  |  |
| without theme pickup notes | 4555 | 2627 | 15 | no |  |  |
| without breakdown melody (bell) | 4519 | 2610 | 32 | no |  |  |
| without coda melody (bell) | 4534 | 2616 | 26 | no |  |  |
| without stop / replay (play once only) | 4492 | 2594 | 48 | no |  |  |
| M-fit attempt 1: no reverb, 2nd voice, build-ups, doubling, wobble, bass motion, title, prelude arp, uneven hats, ritardando, pickup | 3675 | 2188 | 454 | no | 8.354 | 7.068 |
| M-fit attempt 2: attempt 1 + no echo | 3548 | 2135 | 507 | no | 8.347 | 7.017 |
| M-fit attempt 3: attempt 2 + no breakdown/coda melodies + no stop/replay | 3386 | 2042 | 600 | yes | 8.334 | 7.039 |

Only the third reduction fits level M — a piece without reverb, echo, second voice, build-ups, bass movement,
breakdown and coda melodies, ritardando or a stop button. **Decision: level L.**

### Compression and encoding

See `benchmarks.md`: nine strategies compared on the complete URL in QR bits. Only decimal digits in a numeric segment fit.

## Run log (`log.csv`)

| id | name | minified | deflated | of v40-L | s | LUFS | PQ | CE | kept | note |
|---|---|---:|---:|---:|---:|---:|---:|---:|:---:|---|
| 001 | proto-A-chiptune | 2007 | 1271 | 50.65 | 40.0 | -11.39 | 7.783 | 6.081 | ✓ | Phase B prototype | QR v32-M zxing=ok |
| 002 | proto-C-bytebeat | 935 | 597 | 27.77 | 42.0 | -9.36 | 7.397 | 4.701 | ✓ | Phase B prototype | QR v23-M zxing=ok |
| 003 | proto-B-softsynth | 4459 | 2540 | 93.72 | 144.0 | -10.73 | 8.074 | 6.923 | ✓ | Phase B prototype (draft 3 mix) | QR v39-L zxing=ok |
| 004 | song-d4 | 4460 | 2541 | 93.75 | 144.0 | -10.89 | 8.084 | 6.921 |  | draft 4: brighter hats/lead, kick -1 dB |
| 005 | song-d5 | 4468 | 2548 | 94.0 | 144.0 | -10.64 | 8.108 | 6.814 |  | draft 5: denser reverb, pad up an octave, lead follows brightness |
| 006 | song-d6 | 4298 | 2488 | 91.97 | 144.0 | -10.47 | 8.338 | 7.18 | ✓ | d6: triangle lead, consolidated source, bass bounce, 7th voicing in breakdown | QR v39-L zxing=ok |
| 007 | song-d7 | 4447 | 2580 | 95.08 | 144.0 | -10.31 | 8.333 | 7.21 | ✓ | d7: fills, bell doubling in finale', pad wobble, bytebeat glitch, arp in prelude, theme pickup, title | QR v39-L zxing=ok |
| 008 | song-d8 | 4546 | 2628 | 96.71 | 144.0 | -10.29 | 8.332 | 7.204 |  | d8: chord-aware second voice (also in theme'), bass approach notes, crashes |
| 009 | song-rc1 | 4562 | 2633 | 96.88 | 144.0 | -10.34 | 8.339 | 7.199 | ✓ | rc1: bass ducks under kick, uneven hats, esbuild->terser build | QR v40-L zxing=ok |
| 010 | song-rc2 | 4569 | 2640 | 97.12 | 142.08 | -10.77 | 8.29 | 7.138 | ✓ | rc2: arp/hat peaks tamed, 74 bars, bell doubling gated by lead layer | QR v40-L zxing=ok |
| 011 | song-rc3 | 4569 | 2638 | 97.05 | 142.08 | -10.59 | 8.314 | 7.179 | ✓ | rc3: hats .8, arp .18 with 1 ms attack | QR v40-L zxing=ok |
| 012 | final | 4569 | 2637 | 97.02 | 142.08 | -10.59 | 8.314 | 7.179 | ✓ | FINAL: shipped in output/ (loop bootstrap, v40-L) | QR v40-L zxing=ok |

