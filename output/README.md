# QR Symphony

A complete piece of electronic music — synthesizer, score and player — inside **one QR code**.

`final.png` holds a single `data:text/html,…` URL of 6568 characters. Nothing is downloaded and nothing is
stored as audio: the page computes all 2 min 22 s of stereo sound itself, sample by sample, and plays it with Web Audio.

> **Honest note.** This was composed and mixed by measurement, not by ear: nothing in the build environment can listen.
> Every statement about the sound below is a signal measurement or music-theory reasoning. `final.wav` is the thing to judge.

## How to use it

1. Scan `final.png` (or `final.svg`) with a scanner that lets you **copy the raw text**. The code contains a `data:` URL,
   not a web address, so "open in browser" buttons generally do nothing.
2. Paste the text into the address bar of **Firefox** and press Enter.
3. Tap **▶ PLAY**. Tap again to stop, once more to play from the start. At the end the button returns to PLAY by itself.

No phone at hand? `final-url.txt` contains exactly the same text.

Scanning a version-40 code (177 × 177 modules, the densest QR size) needs a little care:

- Show `final.png` at 100 % or an integer zoom (it is 1480 px wide, 8 px per module) or print it at least 9–10 cm wide. Keep the white border.
- Let the code fill most of the camera frame, hold still, avoid glare.
- Error correction is level L, so the code forgives very little dirt or damage.
- Simulated camera degradations (software decoder, see `statistics.txt`): still decodes at 3 camera pixels per module with
  blur, noise, JPEG artefacts and tilt combined; fails at 2.5. Clean, it decodes down to 1.5 px per module. Up to about
  0.6 % of randomly flipped modules are corrected. **A real phone camera was not available for testing.**

## Browser compatibility

| Browser | Status |
|---|---|
| Firefox, desktop | **Tested**: Mozilla Firefox 160.0 (build 20261104181552), geckodriver 0.37.1 — URL pasted into the real address bar; and Playwright's Firefox 155.0. Needs Firefox ≥ 113 (`DecompressionStream`). |
| Firefox for Android | Same engine and no desktop-only API is used, but **not run here**. |
| Chrome / Chromium | Works (tested: Chromium 153.0.8010.12, Google Chrome 157.0.8103.51). A by-product — Chrome compatibility was not a goal. |
| Safari / iOS | Untested. |

- Autoplay rules: no audio object exists before the tap; the `AudioContext` is created inside the click handler.
  Verified with Firefox's default autoplay blocking active (a context created without a gesture stays suspended there).
- Offline: verified with networking disabled; the page makes zero requests.
- After the tap Firefox needs about 0.3–1 s to open the audio device. The first bar is rendered immediately, the other
  73 bars are rendered ahead in the background at about 25× real time (desktop), so playback itself needs no script.

## What is inside

### 1. Packing — why this fits at all

```
data:text/html,<svg/onload=…202-byte bootstrap…>1327526228…  (6351 decimal digits)
└───────────── QR byte segment, 217 characters ─────────────┘└──── QR numeric segment ────┘
```

A QR code's limit is **bits**, not characters: a version-40 symbol at level L holds 23,648 data bits. Byte mode
spends 8 bits per character; numeric mode spends only 3⅓ bits per digit and wastes almost nothing (99.7 % efficient).

1. `src/song.js` (18,040 bytes, readable) is minified with esbuild + terser → 4,569 bytes.
2. zopfli compresses it to a raw DEFLATE stream → 2,637 bytes.
3. Those bytes are read as one big-endian integer and written in decimal → 6351 digits.
4. A 202-byte bootstrap in front does the reverse in the browser: the digits are the text content of an `<svg>`
   element (never rendered, so nothing flashes on screen); `BigInt()` parses them, a loop turns the number back into
   bytes, the browser's built-in `DecompressionStream('deflate-raw')` inflates them and `eval` runs the result.
   **No decompressor is shipped** — the browser already has one.

The result is one ordinary QR symbol with two segments (mixing modes is plain ISO/IEC 18004): no Structured Append,
no ECI, no URL shortener, no server. The URL is longer than 2,953 characters, but it needs fewer bits than 2,953 bytes would.

The same 4,569 bytes of music code, packed in other ways (complete URLs, best possible QR segmentation):

| Strategy | QR bits | of one v40-L code |
|---|---:|---:|
| plain HTML in the URL (percent-escaped), no compression | 37368 | 158.0 % — **does not fit** |
| Base64 of the HTML (data:text/html;base64,) | 49188 | 208.0 % — **does not fit** |
| deflate-raw + Base64 + DecompressionStream | 29452 | 124.5 % — **does not fit** |
| **deflate-raw + decimal digits (numeric segment), 'loop' bootstrap** | 22944 | 97.0 % — fits |
| deflate-raw + decimal digits (numeric segment), 'rx' bootstrap | 22896 | 96.8 % — fits |
| deflate-raw + decimal digits (numeric segment), 'hex' bootstrap | 22680 | 95.9 % — fits |
| deflate-raw + base-43 text (alphanumeric segment) | 23740 | 100.4 % — **does not fit** |
| Brotli + decimal digits | 21251 | 89.9 % — fits |
| LZ-string (URI-safe alphabet), payload only — its ~1.3 KB decoder NOT counted | 36934 | 156.2 % — **does not fit** |
| RegPack (regex dictionary packer, self-extracting) | 30576 | 129.3 % — **does not fit** |
| Roadroller (context-mixing packer, self-extracting) | 29676 | 125.5 % — **does not fit** |

Brotli would be 7 % smaller still, but `DecompressionStream('brotli')` only exists in Firefox ≥ 147 (January 2026) and
not in Chrome, so the more compatible DEFLATE was chosen.

**Error-correction level: L, deliberately.** Level M would leave 2,104 bytes for the compressed code instead of 2,724.
Measured (`../experiments/ablation.json`): to fit M the piece would have to lose its reverb, echo, second voice, all
build-ups, the bass movement, both bell melodies, the ritardando **and** the stop/replay control. That is a significant
musical compromise, so L it is.

### 2. Sound — a "float bytebeat"

Like bytebeat, every sample is computed from a running sample counter; unlike classic bytebeat the arithmetic is
floating point and a few dozen state variables (oscillator phases, envelopes, filter memories) carry over between samples.
48 kHz stereo. One bar is rendered into an `AudioBuffer` and queued sample-accurately behind the previous one.

| Layer | How it is made |
|---|---|
| Kick | sine with a fast pitch drop (236 → 46 Hz), `tanh` saturation; it also drives the side-chain "pump" |
| Clap / snare roll | band-passed noise, three 10 ms bursts and a tail |
| Hi-hats, crash | noise high-passed at ~6 kHz; uneven tick levels; open hat from the Lift on |
| Riser + glitch | swept band-pass noise before the two drops; under it a genuine integer bytebeat formula: `(t>>3)*(t>>8\|t>>11)&63` |
| Bass | band-limited saw + sine through a plucked resonant low-pass; rolls in sixteenths, bounces by octaves, steps into the next chord |
| Pad | 12 detuned band-limited saws (4 notes × 3), spread left/right, low-pass following a brightness curve with a slow wobble |
| Arpeggio | two detuned saws through a plucked filter, accents in a 3-3-2 pattern |
| Lead (+ second voice) | triangle waves with glide and delayed vibrato; the second voice picks the nearest chord note below |
| Bell | two-operator FM, detuned between the ears |
| Effects | dotted-eighth ping-pong echo; 8-line feedback-delay reverb (Householder matrix, damped); soft-clip master |

Sawtooths use polyBLEP anti-aliasing. Noise comes from a seeded xorshift generator, so every playback is identical.

Two decisions were taken from measurements rather than taste (see `../experiments/README.md`): the lead became a triangle
wave after a layer-ablation showed that the original triple-saw lead was the only layer that *lowered* the scores of a
quality-prediction model, and the reverb delay lengths were shortened after an impulse-response analysis showed a sparse tail.

### 3. Score — computed, not stored

Everything is written in **scale degrees of D minor**, so chords, arpeggios, sequences and the key change are arithmetic:

- one character per bar names the chord root (72 characters for the whole piece); upper/lower case marks the two
  chromatic alterations used (raised 7th → major dominant, raised 3rd → the final major chord);
- melodies are (pitch, length) letter pairs; five one-bar motifs and one two-bar hook are reused by concatenation;
- which layers play, and how bright each section is, are two 10-entry tables.

### 4. The piece — D minor, 125 BPM, nine 8-bar sections

| # | Section | Bars | What happens |
|---|---|---|---|
| 0 | Prelude | 1–8 | pad swells in; a bell states the theme at half speed; the arpeggio joins half-way |
| 1 | Groove | 9–16 | kick, off-beat bass, hats; the arpeggio filter opens; two pickup notes |
| 2 | Theme | 17–24 | lead plays the 8-bar question: Dm–B♭–F–C, Dm–B♭–Gm–**A** (half cadence) |
| 3 | Theme′ | 25–32 | the answer with a second voice, cadence Gm–A–Dm; riser, snare roll, glitch |
| 4 | Lift | 33–40 | B♭–C–Am–Dm, a rising hook in a higher register; bouncing bass, open hats |
| 5 | Breakdown | 41–48 | drums out; the motif sequenced down a circle of fifths over seventh chords; build-up |
| 6 | Finale | 49–56 | the hook a whole tone higher, in E minor — reached through C major, a chord both keys share |
| 7 | Finale′ | 57–64 | second voice, bell doubling every lead note, closing B–Em cadence |
| 8 | Coda | 65–72 | bell recalls the motif; ritardando; final chord **E major**; reverb tail |

The motif (A–D–F, E–D with a 3+3+2 rhythm) appears in four guises: at half speed (Prelude), as the theme, as a
three-note fragment in a descending sequence (Breakdown), and as the farewell (Coda).

## Files

| File | What it is |
|---|---|
| `final.png` | the QR code: version 40, level L, 1480 × 1480 px, 4-module quiet zone |
| `final.svg` | the same modules as vector graphics |
| `final-url.txt` | the exact URL, 6568 bytes, nothing else in the file |
| `final.html` | readable, commented source of the page; renders audio bit-identical to the packed URL |
| `final.wav` | the piece, 2 min 22 s, 48 kHz 16-bit stereo, rendered from the JavaScript recovered **from the final URL** |
| `statistics.txt` | every measured number |
| `README.md` | this file |

`../src/song.js` is the source, `../tools/` the build / render / analysis / test pipeline, `../experiments/` the record
of prototypes, sweeps, benchmarks and verification data.

## What was verified, and how

- **QR round trip**: `final.png` decoded by four decoders (zxing-cpp, opencv, jsqr, zxing-wasm) and the rasterised `final.svg` by one;
  every result is byte-identical to `final-url.txt`. Version, level and mask were also read straight from the image's format bits,
  and a second, independent encoder (segno) given the same segments produces exactly the same module matrix.
- **`final.wav` is the real thing**: it is produced by running the JavaScript extracted from the URL in a mock browser
  that records every scheduled buffer. Real Firefox schedules the same buffers: max sample difference 6.0e-08
  (one unit in the last place of a 32-bit float: `sin`/`tanh`/`pow` round differently between JavaScript engines).
- **Firefox**: page loads offline; nothing touches audio before the click; click → context running, clock advancing,
  non-silent signal at the destination; 74 buffers scheduled gap-free; stop and replay work; a full-length
  real-time playback returned to PLAY by itself (142.1 s in Playwright Firefox; 142.8 s in stock Firefox).
- **Notes**: 228 of 228 measured notes of lead and bell are within 15 cents of the intended score (independent decoder).
- **Signal**: peak -0.86 dBFS, no clipped samples, -10.59 LUFS, no leading silence, tail fades to digital silence,
  mono-compatible, per-section key matches the score (D-minor pitch set, then E minor, last chord E major).

Not verified: how it sounds to a person; scanning with a physical phone; Firefox for Android; Safari.

## Rebuild

```
npm install                                   # terser, esbuild, zxing-wasm, jsqr …
python -m venv .venv --system-site-packages   # then: pip install segno qrcodegen zxing-cpp selenium
python tools/release.py build                 # output/final.* + offline verification
python tools/test_browser.py output/final-url.txt --out experiments/verification --chromium
python tools/release.py docs                  # statistics.txt and this README
python tools/pipeline.py src/song.js --name my-idea --keep --aesthetics    # one experiment, logged
```
