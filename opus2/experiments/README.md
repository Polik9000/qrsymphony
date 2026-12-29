# Opus 2 — what was tried, measured and decided

Everything here was produced by the tools in `../tools/`. **No step involved listening.** Decisions rest on
signal measurements, symbolic checks of the score, music-theory reasoning and two models:

- *Audiobox Aesthetics* — a neural predictor of human ratings: PQ = production quality, CE = content enjoyment (1–10).
  It is noisy: differences below about ±0.05 were treated as no difference.
- an *AudioSet tagger* (Audio Spectrogram Transformer) — which of 527 everyday labels fit the audio. The columns
  below are the best score within a family of labels (e.g. "singing" = Singing, Choir, Opera, Vocal music …).

Files: `log.csv` (one row per pipeline run), `kept/` (immutable snapshots: score, engine, minified code, URL, WAV,
metrics), `sweeps.csv` + `sweeps/*.json` (all A/B variants and their exact patches), `decision.json`, `iterations.json`,
`reference/` (real recordings used as a measuring scale, with sources), `verification/` (data behind `output/statistics.txt`).

## 1. The measuring scale: real recordings on the same two models

| anchor | what | PQ | CE | tagger: top labels |
|---|---|---:|---:|---|
| piano | solo piano, Mozart sonata K.545, Allegro | 7.521 | 7.498 | Piano 0.548, Keyboard (musical) 0.453, Electric piano 0.292, Musical instrument 0.28 |
| strings | string orchestra, Mozart K.525, Allegro | 8.246 | 8.101 | Violin, fiddle 0.525, Cello 0.368, Musical instrument 0.354, Bowed string instrument 0.328 |
| quartet | string quartet, Mozart K.421 | 7.932 | 7.929 | Music 0.638, Cello 0.566, Bowed string instrument 0.494, Musical instrument 0.398 |
| flute | flute and orchestra, Mozart K.313 | 7.529 | 7.53 | Flute 0.712, Musical instrument 0.335, Violin, fiddle 0.324, Orchestra 0.197 |
| soprano | soprano solo with orchestra, Mozart K.339 Laudate Dominum | 7.832 | 7.442 | Music 0.781, Orchestra 0.323, Classical music 0.273, Violin, fiddle 0.213 |
| choir | mixed choir with accompaniment, Mozart Ave verum corpus | 6.856 | 5.57 | Choir 0.285, Opera 0.206, Orchestra 0.186, Classical music 0.116 |

Sanity check of the tagger: the first project's piece is labelled Electronica, Trance music, Electronic music, Techno.

## 2. Two prototypes, one shared engine

| prototype | seconds | minified B | deflated B | of v40-L | PQ | CE | tagger: top labels |
|---|---:|---:|---:|---:|---:|---:|---|
| A — classical: opening of an Allegro in G (fortepiano, then strings + flute) | 43.691 | 5676 | 3189 | 115.76 % | 8.056 | 7.197 | Video game music 0.155, Theme music 0.147, Keyboard (musical) 0.137, Background music 0.114 |
| B — vocal: "Jubilate – Alleluia – Amen" for four-part choir, then soft strings | 47.787 | 5708 | 3210 | 116.47 % | 6.121 | 4.985 | Choir 0.133, Speech 0.058, Chant 0.055, Musical instrument 0.053 |

Both prototypes were built on the first, generic engine (fortepiano, pizzicato, strings, flute, soprano, choir) and
neither fitted one code at that stage. Each was debugged (no clipping, tuning verified, voice leading proof-read by
`lint_score.py`) and then frozen.

**Departure from the plan, stated plainly:** the plan allowed one calibration sweep per prototype. The classical
prototype got one (sweep 04). The voice needed three (sweeps 01–03, 20 variants) before it was recognised as
singing at all; that extra effort went to the direction that was *not* chosen, so it did not tilt the decision.

## 3. The decision

| the vocal prototype's music, bars 3–12 | PQ | CE | singing | synthesizer | tagger: top label |
|---|---:|---:|---:|---:|---|
| choir with strings | 6.88 | 5.299 | 0.051 | 0.128 | Organ 0.141 |
| choir alone more scatter and vibrato | 5.681 | 4.762 | 0.189 | 0.014 | Choir 0.189 |
| choir more scatter and vibrato with strings | 6.338 | 4.878 | 0.1 | 0.059 | Choir 0.1 |
| strings only same music | 7.662 | 6.573 | 0.001 | 0.045 | Theme music 0.146 |
| plain oscillator control same music | 7.458 | 5.544 | 0.001 | 0.156 | Organ 0.443 |
| soprano solo with strings | 6.899 | 5.84 | 0.007 | 0.678 | Theremin 0.678 |
| tenor solo with strings | 6.668 | 3.69 | 0.005 | 0.13 | Theremin 0.13 |

The rule, fixed before the prototypes existed: the vocal direction wins only if (a) the voice is heard as singing
rather than as an oscillator, (b) swapping the voices for instruments on the same music does not raise PQ or CE by
more than 0.10, and (c) the piece fits with the voice engine included.

- (a) partly met: the unaccompanied choir with extra scatter passes (0.189 against a midpoint of 0.143, singing far above synthesizer), the frozen prototype is just below (0.133), and the soloists fail (both heard as a theremin). Singing score: frozen prototype 0.133, best variant 0.189,
  plain-oscillator control 0.001, real choir recording 0.285 (midpoint 0.143). Soloists: soprano → Theremin 0.678, tenor → Theremin 0.13.
- (b) failed: the same music scores much higher without the voices: PQ +0.78, CE +1.27 without the voices (against the most choir-like variant: PQ +1.98, CE +1.81).
- (c) not followed to the end, because (b) had already failed: the vocal prototype needed 3,210 bytes for 48 s of music against a budget of 2,724; the slimmed instrumental engine alone is 2,170 bytes.

**Decision: classical instrumental.** Why the voice falls short, as far as the measurements show: a formant synthesizer
at soprano pitch is nearly a pure tone with vibrato (the harmonics are too far apart to trace the formants), and a
choir only becomes recognisable when the singers are scattered so far in pitch that the result scores as poor quality.

## 4. Making it fit

The classical prototype needed 3,189 compressed bytes for 44 seconds of music; the budget behind the
bootstrap is 2,724. For the chosen direction the engine was rewritten without the voice code and with a
fixed filter structure (sweep 05 checked that the removed sound features made no measurable difference). Measured on
the final build: engine + player with a one-note test score 2,170 bytes; the complete page
2,687 bytes — the 73-bar movement costs 517 bytes. The packed parts and how much they repeat:

| part | characters | deflated alone | longest literal repeat | where |
|---:|---:|---:|---:|---|
| 0 | 235 | 149 | 16 | bar 2 again at bar 44 |
| 1 | 385 | 177 | 81 | bar 15 again at bar 53 |
| 2 | 83 | 52 | 10 | bar 1 again at bar 20 |

Sequences, imitations and the transposed recapitulation become repeated text because notes are written as scale
steps from the previous note. Brotli (about 7 % smaller, Firefox ≥ 147 only) was measured and not needed.

## 5. Optimisation iterations (allowed: 6)

| # | what was tried | PQ | CE | deflated B | LUFS | verdict |
|---|---|---:|---:|---:|---:|---|
| D1 | first complete draft: 72-bar sonata movement on the lean instrumental engine | 8.125 | 7.08 | 2634 | -15.8 | baseline |
| 1 | close the drops to silence at section ends; set levels from the stems | 8.131 | 7.082 | 2633 | -15.65 | kept: measured defect removed (models unchanged) |
| 2 | fortepiano string model: softer hammer, slower damper, more string noise | 8.233 | 7.283 | 2633 | -14.7 | kept: PQ +0.10, CE +0.20 on the whole piece |
| 3 | string section and flute: slower bow attack and release (and the fortepiano 2 dB softer) | 8.232 | 7.288 | 2629 | -15.65 | kept (harmless) but no gain on the whole piece: not meaningful |
| 4 | performance rules: more timing scatter between the players | 8.239 | 7.338 | 2629 | -15.6 | kept: CE +0.05, exactly at the noise threshold |
| 5 | the hall: wet level, decay time, damping |  |  |  |  | no variant better than +-0.03: hall left unchanged; not meaningful |
| 6 | composition: a new flute line above the recapitulated theme; tonic - dominant - tonic ending with a held final chord | 8.239 | 7.322 | 2687 | -15.54 | kept by craft: both models neutral (PQ +0.00, CE -0.02); not meaningful by the numbers |

- **D1** — Composed from scratch in the readable score format, proof-read with lint_score.py (2 parallel octaves found and removed), round trip and tuning verified, then logged as the reference for all rounds.
- **1** — In the draft the accompaniment stopped with each section, so the level fell to about -60 dB at four section boundaries, and the solo fortepiano measured 10 dB below the tutti. The bass now plays through to the next section (whole notes instead of half note + rest), the fortepiano is louder and rings longer, the pizzicato and first violins slightly softer: the four gaps are gone (only the two written rests remain) and the solo/tutti difference is about 5 dB. PQ +0.01, CE 0.00: within noise.
- **2** — Sweeps 06 and 07 (13 variants on the solo opening). Single changes: softer hammer PQ +0.08, slower damper CE +0.16, no string noise CE -0.15, brighter hammer CE -0.18. Combined (softer hammer, slower damper, stronger noise in the initial string shape): PQ +0.15, CE +0.50 on the opening, PQ +0.10, CE +0.20 on the whole piece.
- **3** — Sweep 08 (9 variants on the development). Only the slower bow raised PQ (+0.11 on that section); fewer players, more vibrato, wider scatter and a darker or brighter filter were all neutral or worse. The fortepiano, whose peaks had grown with iteration 2, was set 2 dB softer at the same time. On the whole piece: PQ 0.00, CE +0.01.
- **4** — Sweep 09 (8 variants on the whole piece): more or no timing scatter, stronger or no metric accents, longer staccato, more legato, tempo 126 and 138. Only the larger timing scatter reached the threshold (CE +0.05); removing it cost CE -0.09. Tempo 132 confirmed (126 and 138 within noise).
- **5** — Sweep 10 (5 variants on the whole piece). A smaller multi-tap reverb was also measured beforehand and rejected (reverberation time 0.5-0.7 s instead of 2.1 s).
- **6** — Sweep 11 (3 variants on the whole piece). The recapitulation repeated the opening theme literally; the flute line makes the return a variation instead (the brief asks to avoid excessive repetition). The ending had two tonic strokes; the classical close is tonic - dominant - tonic, with the last chord held and the ritardando on the dominant. Neither model reacts to such changes (all variants within +-0.02), so they were kept on musical grounds. Size: 2,629 -> 2,687 bytes, including the fix below. Together with this round, a defect found by reading the code was fixed (not counted as an iteration): a string player's random entry could fall up to 185 samples before the buffer being rendered; it happened 3 times in the piece and would have returned as a 4 ms blip 21.8 s later.

## 6. All sweeps

**Voice development 1 — what makes the choir a choir? (vocal prototype, bars 3-12)** (`sweeps/01-choir.json`)

| variant | PQ | CE | ΔPQ | ΔCE | LUFS | singing | synth | organ | top label |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| base | 7.073 | 5.774 | +0.00 | +0.00 | -12.6 | 0.026 | 0.105 | 0.116 | Organ 0.116 |
| a-cappella | 6.591 | 5.613 | -0.48 | -0.16 | -13.47 | 0.123 | 0.038 | 0.038 | Choir 0.123 |
| tilt-off | 7.106 | 5.671 | +0.03 | -0.10 | -14.97 | 0.015 | 0.121 | 0.133 | Organ 0.133 |
| breath+ | 7.045 | 5.727 | -0.03 | -0.05 | -12.6 | 0.028 | 0.097 | 0.11 | Organ 0.11 |
| vibrato+ | 6.942 | 5.759 | -0.13 | -0.01 | -12.7 | 0.067 | 0.071 | 0.084 | Organ 0.084 |
| five-singers | 7.173 | 5.53 | +0.10 | -0.24 | -13.33 | 0.029 | 0.143 | 0.167 | Organ 0.167 |
| blur+ | 6.273 | 5.126 | -0.80 | -0.65 | -12.6 | 0.134 | 0.026 | 0.041 | Choir 0.134 |
| consonants+ | 7.03 | 5.797 | -0.04 | +0.02 | -12.64 | 0.037 | 0.082 | 0.095 | Organ 0.095 |

**Voice development 2 — stops and noise consonants, other texts (vocal prototype)** (`sweeps/02-consonants.json`)

| variant | PQ | CE | ΔPQ | ΔCE | LUFS | singing | synth | organ | top label |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| base | 6.88 | 5.299 | +0.00 | +0.00 | -12.24 | 0.051 | 0.128 | 0.141 | Organ 0.141 |
| jubilate+alleluia | 6.935 | 5.584 | +0.05 | +0.28 | -13.19 | 0.038 | 0.157 | 0.173 | Organ 0.173 |
| sibilant-test | 7.026 | 5.608 | +0.15 | +0.31 | -12.45 | 0.034 | 0.154 | 0.172 | Organ 0.172 |
| kyrie-like | 6.547 | 5.564 | -0.33 | +0.26 | -13.31 | 0.012 | 0.163 | 0.146 | Electronic organ 0.163 |
| a-cappella | 6.338 | 5.114 | -0.54 | -0.19 | -13.01 | 0.112 | 0.051 | 0.044 | Choir 0.112 |
| a-cappella+jubilate | 5.995 | 5.037 | -0.88 | -0.26 | -14.2 | 0.089 | 0.084 | 0.066 | Choir 0.089 |
| a-cappella+sibilant | 6.267 | 5.272 | -0.61 | -0.03 | -13.17 | 0.109 | 0.07 | 0.06 | Choir 0.109 |
| soft-strings+jubilate | 6.342 | 5.249 | -0.54 | -0.05 | -13.96 | 0.064 | 0.099 | 0.093 | Electronic organ 0.099 |

**Voice development 3 — soloists, the swap test and the oscillator control (vocal prototype)** (`sweeps/03-voices.json`)

| variant | PQ | CE | ΔPQ | ΔCE | LUFS | singing | synth | organ | top label |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| base | 6.88 | 5.299 | +0.00 | +0.00 | -12.24 | 0.051 | 0.128 | 0.141 | Organ 0.141 |
| soprano-solo+strings | 6.899 | 5.84 | +0.02 | +0.54 | -12.35 | 0.007 | 0.678 | 0.034 | Theremin 0.678 |
| tenor-solo+strings | 6.668 | 3.69 | -0.21 | -1.61 | -17.14 | 0.005 | 0.13 | 0.075 | Theremin 0.13 |
| choir-blur-vib-acappella | 5.681 | 4.762 | -1.20 | -0.54 | -13.2 | 0.189 | 0.014 | 0.019 | Choir 0.189 |
| choir-blur-vib+strings | 6.338 | 4.878 | -0.54 | -0.42 | -12.39 | 0.1 | 0.059 | 0.085 | Choir 0.1 |
| strings-only | 7.662 | 6.573 | +0.78 | +1.27 | -19.55 | 0.001 | 0.045 | 0.065 | Theme music 0.146 |
| flute-control | 7.458 | 5.544 | +0.58 | +0.24 | -17.52 | 0.001 | 0.156 | 0.443 | Organ 0.443 |

**Calibration of the classical prototype — the orchestral tutti (bars 9-16)** (`sweeps/04-tutti.json`)

| variant | PQ | CE | ΔPQ | ΔCE | LUFS | strings | keyboard | organ | electronic | top label |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| base | 7.616 | 6.769 | +0.00 | +0.00 | -12.45 | 0.003 | 0.031 | 0.009 | 0.435 | Video game music 0.435 |
| darker | 7.76 | 6.919 | +0.14 | +0.15 | -12.86 | 0.003 | 0.034 | 0.012 | 0.359 | Video game music 0.359 |
| darker-no-hill | 7.786 | 7.009 | +0.17 | +0.24 | -12.74 | 0.004 | 0.055 | 0.03 | 0.26 | Video game music 0.26 |
| six-players | 7.748 | 6.817 | +0.13 | +0.05 | -13.45 | 0.002 | 0.02 | 0.005 | 0.468 | Video game music 0.468 |
| more-scatter | 7.427 | 6.445 | -0.19 | -0.32 | -12.57 | 0.002 | 0.018 | 0.007 | 0.411 | Video game music 0.411 |
| bass-in-quarters | 7.758 | 6.784 | +0.14 | +0.01 | -13.22 | 0.004 | 0.028 | 0.006 | 0.427 | Video game music 0.427 |
| no-keyboard-chords | 7.887 | 6.807 | +0.27 | +0.04 | -12.76 | 0.004 | 0.049 | 0.028 | 0.302 | Video game music 0.302 |
| no-flute | 7.504 | 6.768 | -0.11 | -0.00 | -13.03 | 0.002 | 0.036 | 0.01 | 0.403 | Video game music 0.403 |
| wetter-hall | 7.614 | 6.786 | -0.00 | +0.02 | -11.58 | 0.003 | 0.034 | 0.014 | 0.408 | Video game music 0.408 |

**Slimming the engine — which sound features measurably matter? (classical prototype)** (`sweeps/05-lean.json`)

| variant | PQ | CE | ΔPQ | ΔCE | LUFS | keyboard | organ | electronic | top label |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| base | 8.107 | 7.261 | +0.00 | +0.00 | -14.6 | 0.163 | 0.141 | 0.117 | Keyboard (musical) 0.163 |
| no-body | 8.086 | 7.183 | -0.02 | -0.08 | -16.02 | 0.136 | 0.118 | 0.126 | Keyboard (musical) 0.136 |
| no-flutter | 8.163 | 7.306 | +0.06 | +0.04 | -14.66 | 0.199 | 0.107 | 0.072 | Keyboard (musical) 0.199 |
| one-string-per-key | 8.093 | 7.257 | -0.01 | -0.00 | -14.78 | 0.123 | 0.105 | 0.143 | Video game music 0.143 |
| no-accent-no-breath | 8.089 | 7.211 | -0.02 | -0.05 | -11.81 | 0.144 | 0.155 | 0.112 | Organ 0.155 |
| three-players | 8.08 | 7.264 | -0.03 | +0.00 | -14.14 | 0.143 | 0.096 | 0.123 | Keyboard (musical) 0.143 |

**Iteration 2 — the fortepiano's string model (solo opening, bars 1-8)** (`sweeps/06-fortepiano.json`)

| variant | PQ | CE | ΔPQ | ΔCE | LUFS | keyboard | synth | electronic | top label |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| base | 8.242 | 6.956 | +0.00 | +0.00 | -19.46 | 0.198 | 0.184 | 0.066 | Musical instrument 0.207 |
| hammer-knock | 8.238 | 6.938 | -0.00 | -0.02 | -19.43 | 0.222 | 0.154 | 0.101 | Musical instrument 0.224 |
| brighter-hammer | 8.181 | 6.774 | -0.06 | -0.18 | -21.25 | 0.174 | 0.21 | 0.084 | Synthesizer 0.21 |
| softer-hammer | 8.322 | 6.999 | +0.08 | +0.04 | -17.34 | 0.219 | 0.203 | 0.11 | Piano 0.219 |
| more-sustain | 8.233 | 6.942 | -0.01 | -0.01 | -19.13 | 0.187 | 0.184 | 0.069 | Musical instrument 0.2 |
| wider-unison | 8.231 | 6.901 | -0.01 | -0.06 | -19.97 | 0.184 | 0.151 | 0.085 | Musical instrument 0.19 |
| no-string-noise | 8.226 | 6.805 | -0.02 | -0.15 | -19.35 | 0.291 | 0.336 | 0.082 | Synthesizer 0.336 |
| slow-damper | 8.249 | 7.114 | +0.01 | +0.16 | -18.84 | 0.229 | 0.182 | 0.064 | Musical instrument 0.237 |

**Iteration 2, confirmation of combinations** (`sweeps/07-fortepiano2.json`)

| variant | PQ | CE | ΔPQ | ΔCE | LUFS | keyboard | synth | electronic | top label |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| base | 8.242 | 6.956 | +0.00 | +0.00 | -19.46 | 0.198 | 0.184 | 0.066 | Musical instrument 0.207 |
| damper+soft | 8.365 | 7.352 | +0.12 | +0.40 | -16.68 | 0.221 | 0.19 | 0.071 | Musical instrument 0.235 |
| damper+soft+knock | 8.394 | 7.401 | +0.15 | +0.44 | -16.74 | 0.202 | 0.147 | 0.083 | Musical instrument 0.231 |
| damper+soft+noise | 8.397 | 7.452 | +0.15 | +0.50 | -16.63 | 0.195 | 0.156 | 0.115 | Piano 0.195 |
| damper+soft+knock+noise | 8.414 | 7.465 | +0.17 | +0.51 | -16.7 | 0.18 | 0.097 | 0.134 | Musical instrument 0.201 |
| slower-damper+soft | 8.366 | 7.504 | +0.12 | +0.55 | -16.27 | 0.211 | 0.16 | 0.056 | Musical instrument 0.23 |
| damper+medium-soft+knock | 8.312 | 7.306 | +0.07 | +0.35 | -17.83 | 0.256 | 0.157 | 0.067 | Keyboard (musical) 0.256 |

**Iteration 3 — string section and flute (development, bars 29-42)** (`sweeps/08-strings.json`)

| variant | PQ | CE | ΔPQ | ΔCE | LUFS | strings | organ | keyboard | electronic | top label |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| base | 7.904 | 7.457 | +0.00 | +0.00 | -15.09 | 0.003 | 0.111 | 0.093 | 0.129 | Video game music 0.129 |
| four-players | 7.951 | 7.464 | +0.05 | +0.01 | -15.63 | 0.004 | 0.09 | 0.107 | 0.145 | Video game music 0.145 |
| two-players | 7.821 | 7.246 | -0.08 | -0.21 | -14.34 | 0.003 | 0.153 | 0.134 | 0.137 | Organ 0.153 |
| more-vibrato | 7.805 | 7.359 | -0.10 | -0.10 | -15.11 | 0.007 | 0.095 | 0.084 | 0.156 | Video game music 0.156 |
| wider-spread | 7.869 | 7.282 | -0.04 | -0.17 | -15.19 | 0.004 | 0.126 | 0.107 | 0.132 | Video game music 0.132 |
| darker | 7.89 | 7.477 | -0.01 | +0.02 | -13.86 | 0.003 | 0.145 | 0.114 | 0.109 | Organ 0.145 |
| brighter | 7.927 | 7.452 | +0.02 | -0.00 | -15.99 | 0.004 | 0.077 | 0.077 | 0.181 | Video game music 0.181 |
| slower-bow | 8.013 | 7.453 | +0.11 | -0.00 | -15.58 | 0.004 | 0.123 | 0.096 | 0.118 | Organ 0.123 |
| more-bow-noise | 7.902 | 7.454 | -0.00 | -0.00 | -15.09 | 0.004 | 0.106 | 0.084 | 0.132 | Video game music 0.132 |
| purer-flute | 7.906 | 7.44 | +0.00 | -0.02 | -14.97 | 0.004 | 0.101 | 0.088 | 0.135 | Video game music 0.135 |

**Iteration 4 — performance rules (whole piece)** (`sweeps/09-performance.json`)

| variant | PQ | CE | ΔPQ | ΔCE | LUFS | keyboard | organ | electronic | top label |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| base | 8.232 | 7.288 | +0.00 | +0.00 | -15.65 | 0.131 | 0.054 | 0.114 | Keyboard (musical) 0.131 |
| more-human-timing | 8.239 | 7.338 | +0.01 | +0.05 | -15.6 | 0.136 | 0.047 | 0.111 | Keyboard (musical) 0.136 |
| no-human-timing | 8.204 | 7.198 | -0.03 | -0.09 | -15.62 | 0.129 | 0.052 | 0.122 | Keyboard (musical) 0.129 |
| stronger-accents | 8.228 | 7.29 | -0.00 | +0.00 | -15.55 | 0.133 | 0.053 | 0.109 | Keyboard (musical) 0.133 |
| no-accents | 8.237 | 7.287 | +0.01 | -0.00 | -15.77 | 0.134 | 0.051 | 0.117 | Keyboard (musical) 0.134 |
| longer-staccato | 8.208 | 7.231 | -0.02 | -0.06 | -15.5 | 0.14 | 0.066 | 0.109 | Keyboard (musical) 0.14 |
| more-legato | 8.229 | 7.278 | -0.00 | -0.01 | -15.37 | 0.143 | 0.062 | 0.104 | Keyboard (musical) 0.143 |
| tempo-126 | 8.217 | 7.318 | -0.01 | +0.03 | -15.69 | 0.143 | 0.053 | 0.124 | Keyboard (musical) 0.143 |
| tempo-138 | 8.208 | 7.335 | -0.02 | +0.05 | -15.58 | 0.151 | 0.06 | 0.139 | Keyboard (musical) 0.151 |

**Iteration 5 — the hall (whole piece)** (`sweeps/10-hall.json`)

| variant | PQ | CE | ΔPQ | ΔCE | LUFS | keyboard | organ | electronic | top label |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| base | 8.239 | 7.338 | +0.00 | +0.00 | -15.6 | 0.136 | 0.047 | 0.111 | Keyboard (musical) 0.136 |
| drier | 8.239 | 7.313 | +0.00 | -0.03 | -15.94 | 0.136 | 0.043 | 0.119 | Keyboard (musical) 0.136 |
| wetter | 8.222 | 7.346 | -0.02 | +0.01 | -15.0 | 0.139 | 0.055 | 0.101 | Keyboard (musical) 0.139 |
| longer-decay | 8.238 | 7.335 | -0.00 | -0.00 | -15.69 | 0.136 | 0.049 | 0.107 | Keyboard (musical) 0.136 |
| shorter-decay | 8.237 | 7.32 | -0.00 | -0.02 | -15.54 | 0.134 | 0.045 | 0.116 | Keyboard (musical) 0.134 |
| darker-hall | 8.243 | 7.325 | +0.00 | -0.01 | -15.65 | 0.137 | 0.047 | 0.114 | Keyboard (musical) 0.137 |

**Iteration 6 — composition refinements (whole piece)** (`sweeps/11-composition.json`)

| variant | PQ | CE | ΔPQ | ΔCE | LUFS | keyboard | woodwind | electronic | top label |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| base | 8.239 | 7.338 | +0.00 | +0.00 | -15.6 | 0.136 | 0.003 | 0.111 | Keyboard (musical) 0.136 |
| recap-descant | 8.245 | 7.331 | +0.01 | -0.01 | -15.61 | 0.133 | 0.004 | 0.114 | Keyboard (musical) 0.133 |
| ending | 8.238 | 7.336 | -0.00 | -0.00 | -15.57 | 0.137 | 0.003 | 0.115 | Keyboard (musical) 0.137 |
| both | 8.24 | 7.322 | +0.00 | -0.02 | -15.54 | 0.137 | 0.004 | 0.116 | Keyboard (musical) 0.137 |

## 7. Run log (`log.csv`)

| id | name | minified | deflated | of v40-L | s | LUFS | PQ | CE | kept | note |
|---|---|---:|---:|---:|---:|---:|---:|---:|:---:|---|
| 001 | proto-classical-test | 5676 | 3189 | 115.76 | 43.691 | -14.76 | 8.056 | 7.197 |  | does not fit v40-L |
| 002 | proto-A-classical | 5676 | 3189 | 115.76 | 43.691 | -14.76 | 8.056 | 7.197 | ✓ | Prototype A, frozen: Allegro in G, fortepiano solo then strings+flute tutti (after calibration sweep 04) | does not fit v40-L |
| 003 | proto-B-vocal | 5708 | 3210 | 116.47 | 47.787 | -14.66 | 6.121 | 4.985 | ✓ | Prototype B, frozen: Jubilate/Alleluia for four-part choir (a cappella, then soft strings), after sweeps 01-03 | does not fit v40-L |
| 004 | allegro-d1 | 4604 | 2634 | 96.93 | 135.168 | -15.8 | 8.125 | 7.08 | ✓ | D1: first complete draft of the Allegro in G (72 bars, lean instrumental engine) = baseline for the optimisation iterations | QR v40-L zxing=ok |
| 005 | allegro-it1 | 4602 | 2633 | 96.88 | 135.168 | -15.65 | 8.131 | 7.082 |  | it1: section-end gaps closed (accompaniment plays through), fortepiano louder and longer-ringing, levels from stems |
| 006 | allegro-it2 | 4602 | 2633 | 96.88 | 135.168 | -14.7 | 8.233 | 7.283 |  | it2: fortepiano - softer hammer, slower damper, more string noise (sweeps 06, 07) |
| 007 | allegro-it3 | 4603 | 2629 | 96.76 | 135.168 | -15.65 | 8.232 | 7.288 |  | it3: strings - slower bow attack and release (sweep 08); fortepiano level .55 |
| 008 | allegro-it4 | 4603 | 2629 | 96.76 | 135.168 | -15.6 | 8.239 | 7.338 |  | it4: more timing variation between players (sweep 09) |
| 009 | allegro-it6 | 4652 | 2687 | 98.71 | 137.899 | -15.54 | 8.239 | 7.322 | ✓ | it6: flute line above the recapitulated theme; I-V-I ending with held final chord (sweep 11, models neutral: kept by craft); fix: string players never start inside already-played audio | QR v40-L zxing=ok |

