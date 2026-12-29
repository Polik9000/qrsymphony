# QR Opus 2 — Allegro in G

A classical movement for fortepiano, strings and flute — the instruments, the score and the player — inside **one QR code**.

`final.png` holds a single `data:text/html,…` URL of 6688 characters. Nothing is downloaded and nothing is stored
as audio: the page works out all 2 min 18 s of stereo sound itself, note by note, and plays it with Web Audio.

It is the companion of the first QR piece (the electronic one in `../../output/`), not a replacement for it: same
container, opposite musical world — no drums, no synthesizer lead, but an 18th-century form written in 18th-century shorthand.

> **Honest note.** This was composed, orchestrated and mixed without anyone hearing it: nothing in the build environment
> can listen. Every statement about the sound below is a measurement, a score from one of two models, or music-theory
> reasoning. `final.wav` is the thing to judge — and `prototype-vocal.wav`, if you want to check the choice described below.

## How to use it

1. Scan `final.png` (or `final.svg`) with a scanner that lets you **copy the raw text**. The code contains a `data:` URL,
   not a web address, so "open in browser" buttons generally do nothing.
2. Paste the text into the address bar of **Firefox** and press Enter.
3. Tap **▶ PLAY**. Tap again to stop, once more to play from the start. At the end the button returns to PLAY by itself.

No phone at hand? `final-url.txt` contains exactly the same text; `final.html` is the same page in readable form.

Scanning a version-40 code (177 × 177 modules, the densest QR size) needs a little care: show `final.png` at 100 % or an
integer zoom (1480 px wide, 8 px per module) or print it at least 9–10 cm wide, keep the white border, fill the
camera frame, avoid glare. Error correction is level L, so the code forgives little dirt. Simulated camera degradations are
in `statistics.txt`. **A real phone camera was not available for testing.**

## Browser compatibility

| Browser | Status |
|---|---|
| Firefox, desktop | **Tested**: Mozilla Firefox 160.0 (build 20261104181552), geckodriver 0.37.1 — URL pasted into the real address bar; and Playwright's Firefox 155.0. Needs Firefox ≥ 113 (`DecompressionStream`). |
| Firefox for Android | Same engine and no desktop-only API is used, but **not run here**. |
| Chrome / Chromium | tested: Chromium 153.0.8010.12, Google Chrome 157.0.8103.51. A by-product — only Firefox was required. |
| Safari / iOS | Untested. |

No audio object exists before the tap (the `AudioContext` is created inside the click handler); the page makes no network
request. After the tap the first 1.4 seconds are computed at once and the rest is rendered ahead in the background, about
26× faster than real time on the test machine, so playback itself needs no script.

## The piece

*Allegro in G major*, 73 bars at ♩ = 132, a compact sonata movement. The fortepiano leads; the orchestra is
strings (violins, violas, cellos, double basses), a flute and pizzicato basses.

| Bars | Section | What happens |
|---|---|---|
| 1–8 | First theme | fortepiano alone: a falling triad in long notes answered by a rising scale; half cadence with a sigh in bar 4, full cadence with a trill in bar 8 |
| 9–14 | Transition | the orchestra takes the theme's head, forte; the scale now climbs through C♯ into D major; three hammer strokes on its dominant and a rest (the "medial caesura") |
| 15–22 | Second theme (D major) | a singing line built on appoggiaturas: fortepiano over held strings and plucked bass, then the flute with violins an octave below, closing with a trill |
| 23–28 | Closing group | running scales in fortepiano, violins and flute together, cadence with a long trill, a fanfare on the D major chord |
| 29–32 | Development | the first theme turns to D minor, low and quiet in the violins |
| 33–37 | | its head wanders: cellos in A minor, answered by the violins; the same a step lower in G major (a "Fonte" sequence) |
| 38–42 | | a long dominant pedal, the scale idea rising with a crescendo; a held seventh chord and a ritardando |
| 43–50 | Recapitulation | first theme, ornamented, with soft strings underneath and a new flute line floating above it |
| 51–52 | | two bars of transition that stay in the home key |
| 53–60 | | second theme in G major (fortepiano, then flute and violins) |
| 61–66 | | closing group in G major |
| 67–73 | Coda | the theme's head over a tonic pedal, glancing at C major; a rising arpeggio and three closing chords |

The tonal plan is the classical one: both themes of the exposition come back in the recapitulation, the second one moved
from the dominant to the tonic. Every cadence, sequence and suspension is a stock figure of the galant style; the tunes are
original, not taken from any existing piece.

## What is inside

### 1. Packing — why this fits at all

```
data:text/html,<svg/onload=…202-byte bootstrap…>5903925469…  (6471 decimal digits)
└───────────── QR byte segment, 217 characters ─────────────┘└──── QR numeric segment ────┘
```

The packing is the proven one from the first project, unchanged: the readable page (18,062 bytes) is minified
(esbuild, then terser) to 4,652 bytes, zopfli compresses that to a raw DEFLATE stream of **2,687 bytes**
(the code can hold 2,724), the bytes are written as one decimal number, and a 202-byte bootstrap lets
the browser's own `DecompressionStream` undo it. A QR code's limit is bits, not characters, and digits cost only 3⅓ bits each.
Result: one ordinary version-40 symbol at level L, 98.71 % full (304 bits to spare).
No Structured Append, no server, no decompressor shipped. Brotli would have bought about 7 % more room at the price of
Chrome and older Firefox versions; it was not needed.

### 2. The score — 18th-century shorthand, compressed twice

Classical music has many more notes than a dance track and far less literal repetition, so the notation had to do the work.

- **Only the essentials are written down**: the melody, a second line where there is one, and a *figured bass* — a bass
  line with numbers that name the chord above each note (6, 6/4, 7, 6/5, 4/3). That is how continuo parts were actually
  written in Mozart's time. The page contains a small **continuo player** that realises the figures: broken chords
  (Alberti bass) for the fortepiano's left hand, and inner voices for second violins and violas, voiced under the melody.
- **One character per note**: the character encodes how many scale steps the note lies from the previous one and how long
  it lasts. Rests, octave leaps, accidentals, trills, staccato, figures and changes of key are single escape characters.
- **Steps instead of pitches**: because notes are relative and counted in steps of the current key, a sequence, an
  imitation or a recapitulation in another key is *the same text again* — and DEFLATE stores a repeated text as a short
  back-reference. Measured: the longest stretch of the packed melody that occurs twice is 81 characters (bar 15 = bar 53) — the second
  theme, written in D major in the exposition and in G major in the recapitulation.
- The whole score is 703 characters for 513 written notes. Engine and player alone compress to
  2,170 bytes; the complete page to 2,687 — **the music itself costs 517 bytes.**
- Who plays (16 "voices": instrument, role, rhythm, register, level, seat) and how each section is scored and shaded
  (dynamics from pp to ff, gliding; a ritardando at phrase ends) are two short tables.

Trills are played out as alternating notes; players are deliberately not quite together and not quite equally loud
(seeded, so every playback is identical).

### 3. The instruments

| Instrument | How it is made |
|---|---|
| Fortepiano | Karplus–Strong strings: a delay line one period long fed back through a gentle low-pass. Two strings per key, two cents apart; an all-pass filter tunes the fractional part of the period (measured: every fortepiano note within 3.03 cents); a softer or harder "hammer" (a wider or narrower initial bump) follows the dynamics; a slow damper falls when the key is released, so notes ring a little into the next one |
| Pizzicato basses | the same strings, duller and shorter |
| Strings | three players per part, each with their own tuning error (up to ±7 cents), entry time and vibrato; band-limited sawtooth waves with bow noise through a resonant low-pass that opens with the pitch; a slight bow accent at the start of each note |
| Flute | one player of the same kind: a sawtooth filtered down to little more than its first two harmonics, with breath noise |
| Hall | eight feedback delay lines (Householder matrix, damped highs); measured reverberation time 2.15 s (2.48 / 1.91 / 0.77 / 0.4 s at 250 Hz / 1 kHz / 4 kHz / 8 kHz) |

Sawtooths use polyBLEP anti-aliasing; all randomness comes from a seeded xorshift generator.

## How the direction was chosen

Two prototypes were built first, on one shared engine, and frozen (`prototype-classical.wav`, `prototype-vocal.wav`):
the opening of this Allegro, and a "Jubilate – Alleluia – Amen" for four-part choir with strings. The singers were formant
synthesis: the same sawtooth through vocal-tract resonances that move from vowel to vowel; consonants were made by
moving the resonances (l, j, m), by briefly silencing the voice (b) or by noise (t).

Since nothing here can listen, two models judged them: Audiobox Aesthetics (a predictor of human quality ratings: PQ =
production quality, CE = content enjoyment, 1–10) and an audio tagger trained on AudioSet (which of 527 labels fit).
Freely licensed recordings of Mozart from Wikimedia Commons were run through the same models as a scale (sources and
licences: `../experiments/reference/SOURCES.md`; they are not part of the deliverables).

| | PQ | CE | tagger hears | size |
|---|---:|---:|---|---:|
| prototype, classical | 8.056 | 7.197 | Video game music 0.155, Theme music 0.147, Keyboard (musical) 0.137 | 3,189 B |
| prototype, vocal | 6.121 | 4.985 | Choir 0.133, Speech 0.058, Chant 0.055 | 3,210 B |
| the vocal music, choir doubled by strings | 6.88 | 5.299 | Organ 0.141 | |
| the vocal music with the voices replaced by strings | 7.662 | 6.573 | Theme music 0.146 | |
| *real recording:* solo piano, Mozart sonata K.545, Allegro | 7.521 | 7.498 | Piano 0.548, Keyboard (musical) 0.453, Electric piano 0.292 | |
| *real recording:* string orchestra, Mozart K.525, Allegro | 8.246 | 8.101 | Violin, fiddle 0.525, Cello 0.368, Musical instrument 0.354 | |
| *real recording:* string quartet, Mozart K.421 | 7.932 | 7.929 | Music 0.638, Cello 0.566, Bowed string instrument 0.494 | |
| *real recording:* flute and orchestra, Mozart K.313 | 7.529 | 7.53 | Flute 0.712, Musical instrument 0.335, Violin, fiddle 0.324 | |
| *real recording:* soprano solo with orchestra, Mozart K.339 Laudate Dominum | 7.832 | 7.442 | Music 0.781, Orchestra 0.323, Classical music 0.273 | |
| *real recording:* mixed choir with accompaniment, Mozart Ave verum corpus | 6.856 | 5.57 | Choir 0.285, Opera 0.206, Orchestra 0.186 | |

The rule had been fixed in advance: the vocal direction wins only if the voice is heard as singing rather than as an
oscillator **and** replacing it by instruments does not improve the scores **and** it fits. The findings:

- A solo soprano was labelled "Theremin 0.678", a tenor "Theremin 0.13". A formant synthesizer at soprano pitch is
  almost a pure tone with vibrato — which is exactly what a theremin is.
- The choir *was* recognised as a choir, but weakly (score 0.189 at best, against 0.001 for a plain
  oscillator and 0.285 for a real choir recording), only when sung unaccompanied with a lot of scatter between
  the singers — and that version scored worst on quality (PQ 5.681, CE 4.762). Doubled by strings
  it was heard as an organ.
- Taking the voices out of the same music raised PQ by 0.78 and CE by 1.27: the voices were hurting.
- Both prototype engines were far over budget; the one without voices could be slimmed to fit.

So the classical direction was chosen on the evidence, not because it was easier. The vocal prototype is delivered as it
was, so that the decision can be checked by ear.

## Optimisation

The first complete draft was followed by the allowed six rounds; each one is a hypothesis, one or more variants rendered
through the real engine, and a verdict from the measurements (`../experiments/README.md` has the tables). "Meaningful"
was fixed in advance: PQ or CE up by at least 0.05, or a measured defect removed.

| # | What was tried | PQ | CE | bytes | Verdict |
|---|---|---:|---:|---:|---|
| D1 | first complete draft: 72-bar sonata movement on the lean instrumental engine | 8.125 | 7.08 | 2634 | baseline |
| 1 | close the drops to silence at section ends; set levels from the stems | 8.131 | 7.082 | 2633 | kept: measured defect removed (models unchanged) |
| 2 | fortepiano string model: softer hammer, slower damper, more string noise | 8.233 | 7.283 | 2633 | kept: PQ +0.10, CE +0.20 on the whole piece |
| 3 | string section and flute: slower bow attack and release (and the fortepiano 2 dB softer) | 8.232 | 7.288 | 2629 | kept (harmless) but no gain on the whole piece: not meaningful |
| 4 | performance rules: more timing scatter between the players | 8.239 | 7.338 | 2629 | kept: CE +0.05, exactly at the noise threshold |
| 5 | the hall: wet level, decay time, damping | — | — | — | no variant better than +-0.03: hall left unchanged; not meaningful |
| 6 | composition: a new flute line above the recapitulated theme; tonic - dominant - tonic ending with a held final chord | 8.239 | 7.322 | 2687 | kept by craft: both models neutral (PQ +0.00, CE -0.02); not meaningful by the numbers |

## Files

| File | What it is |
|---|---|
| `final.png` | the QR code: version 40, level L, 1480 × 1480 px, 4-module quiet zone |
| `final.svg` | the same modules as vector graphics |
| `final-url.txt` | the exact URL, 6688 bytes, nothing else in the file |
| `final.html` | readable, commented source of the page; renders audio bit-identical to the packed URL |
| `final.wav` | the piece, 2 min 18 s, 48 kHz 16-bit stereo, rendered from the JavaScript recovered **from the final URL** |
| `prototype-classical.wav` | the frozen classical prototype (opening of the Allegro, earlier engine) |
| `prototype-vocal.wav` | the frozen vocal prototype (choir "Jubilate – Alleluia – Amen") |
| `statistics.txt` | every measured number |
| `README.md` | this file |

`../src/scores/allegro.py` is the music as written, `../src/engine.js` the instruments and player, `../tools/` the
composer, build, render, analysis and test tools, `../experiments/` the record of prototypes, sweeps and verification data.

## What was verified, and how

- **QR round trip**: `final.png` decoded by four decoders (zxing-cpp, opencv, jsqr, zxing-wasm) and the rasterised `final.svg` by one; every
  result is byte-identical to `final-url.txt`. Version, level and mask were read from the image's own format bits, and a
  second, independent encoder (segno) produces exactly the same module matrix.
- **`final.wav` is the real thing**: it is produced by running the JavaScript extracted from the URL in a mock browser
  that records every scheduled buffer. Real Firefox computes exactly the same samples: every buffer captured in both Firefox builds is bit-identical to the reference render. `final.html` renders bit-identical audio.
- **Firefox**: the exact URL loads offline; nothing touches audio before the click; click → context running, clock
  advancing, non-silent signal at the output; 101 buffers scheduled without a gap; stop and replay work; a
  **full-length real-time playback** returned to PLAY by itself (138.2 s in Playwright Firefox; 137.9 s in stock Firefox).
- **The notes**: the page reads back exactly the notes the composer tool packed. Rendered one voice at a time and each
  note measured on its own (damper and releases shortened for the measurement only), 1616 of 1616 notes are within
  15 cents of equal temperament (largest deviation 9.53 cents). Measured exactly as rendered, 1539 of 1618
  are: the rest are notes of fast passages whose predecessor is still ringing, which pulls the measured pitch towards it.
  0 parallel fifths or octaves between the written parts; the 21 notes that fall on a beat
  without belonging to the chord are the intended appoggiaturas and passing notes.
- **The tonal plan**: a key-finding algorithm (Krumhansl–Kessler profiles) gives the key the score is in for
  9 of 9 formal sections when run on the notes the page actually played, and for 6 of
  9 when run on the audio. The audio exceptions, bars 1-8 (B minor), bars 9-14 (A major), bars 43-50 (B minor), are closely related keys: B minor shares
  six of its seven notes with G major, and the transition ends by dwelling on the A-major chord (details in `statistics.txt`).
- **Signal**: peak -2.62 dBFS, no clipped samples, -15.54 LUFS, no leading silence, the hall fades to silence.
- **Models**: PQ 8.239, CE 7.322 (the six real recordings: PQ 6.856–8.246, CE 5.57–8.101); the tagger's
  top labels are Keyboard (musical) 0.138, Piano 0.131, Electric piano 0.119, Video game music 0.115 — it hears a keyboard instrument, and still something of a game soundtrack in the orchestral
  passages. The synthetic strings are not mistaken for real ones.
- **The first project**: all 174 of its files were fingerprinted (SHA-256) before this work and compared
  afterwards: every file byte-identical, none added or removed.

Not verified: how it sounds to a person; scanning with a physical phone; Firefox for Android; Safari.

## Rebuild

```
cd opus2
../.venv/Scripts/python.exe tools/release.py build        # compose, minify, pack, QR, wav, html, offline checks
../.venv/Scripts/python.exe tools/test_browser.py output/final-url.txt --out experiments/verification --chromium
../.venv/Scripts/python.exe tools/release.py docs         # statistics.txt and this README
../.venv/Scripts/python.exe tools/compose.py src/scores/allegro.py --print     # the harmony, bar by bar
../.venv/Scripts/python.exe tools/lint_score.py build/allegro.js               # proof-read the voice leading
```
