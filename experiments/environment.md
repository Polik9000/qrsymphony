# Environment inventory (Phase A)

Inspected on 2026-11-12, Windows 11 Home 10.0.26300, Intel Core i5-12500H (12 cores / 16 threads), 15.7 GB RAM.

## What was found

| Tool | Found | Used for |
|---|---|---|
| Node.js 24.21 (V8 13.6) | yes | rendering the piece (`tools/render.mjs`), minifying, JS QR decoders |
| Python 3.14.7 | yes | analysis, QR, zopfli, browser automation |
| numpy 2.5, scipy 1.18, matplotlib 3.11, pillow 12.3 | yes | signal analysis, plots, images |
| opencv-python 5.0 | yes | QR decoder #2 |
| zopfli 0.4.3, brotli 1.2 (Python) | yes | DEFLATE / Brotli compression |
| playwright 1.63 (Python) | yes | drives Firefox and Chromium |
| torch 2.13 (CPU) | yes | made the Audiobox-Aesthetics proxy model cheap to add |
| FFmpeg, SoX | no | not needed — WAV files are written directly |
| Firefox (system install) | **no** | — |
| Playwright browser cache | Chromium 153, a Firefox 159 build that did **not** match Playwright 1.63 | matching Firefox 155 build downloaded |
| Google Chrome 157 | yes | compatibility note only |
| QR libraries, zxing, JS minifier | no | installed project-locally |
| "Claude in Chrome" browser tools | not connected in this session | not used |
| Audio output devices | yes (Realtek, NVIDIA) | all browser tests run muted (`media.volume_scale = 0`, `--mute-audio`) |

## What was installed (nothing system-wide)

- npm, in the project: `terser`, `esbuild`, `roadroller`, `zxing-wasm`, `jsqr`, `pngjs`, `lz-string`, `regpack`.
- pip, into the project's `.venv` (created with `--system-site-packages`): `segno`, `qrcodegen`, `zxing-cpp`, `selenium`, `audiobox_aesthetics`.
- Browsers: Playwright's Firefox 155 build (into the existing `ms-playwright` cache); **stock Mozilla Firefox 160.0** and
  geckodriver 0.37.1, fetched by Selenium Manager into `~/.cache/selenium`.
- Model weights for Audiobox Aesthetics (Hugging Face cache).

## Feature probes in the browsers (top-level `data:` page)

| Probe | Firefox 155 (Playwright) | Firefox 160 (stock) | Chromium 153 |
|---|---|---|---|
| `DecompressionStream('deflate-raw')` | yes | yes | yes |
| `DecompressionStream('brotli')` | yes | yes | **no** |
| `DecompressionStream('zstd')` | no | no | no |
| `Uint8Array.fromHex` | yes | yes | yes |
| `isSecureContext` | false | false | false |
| `AudioWorkletNode` | undefined | — | — |
| `new AudioContext({sampleRate})` honoured | yes (44100 and 48000 tried) | 48000 requested, 48000 obtained | yes (44100 and 48000 tried) |
| time until a new context is `running` | 0.28–0.35 s (first in a process: up to 1.1 s) | 0.56 s | 0.02–0.07 s |
| context created without a user gesture | — | stays `suspended` (autoplay blocking active) | — |

From the web (checked 2026-11-12): Brotli in `DecompressionStream` shipped in Firefox 147 (13 Jan 2026) —
[Firefox 147 release notes](https://www.firefox.com/firefox/147.0/releasenotes/),
[Bugzilla 1921583](https://bugzilla.mozilla.org/show_bug.cgi?id=1921583); `Uint8Array.fromHex` in Firefox 133,
Chrome 140, Safari 18.2 — [MDN](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Uint8Array/fromHex),
[caniuse](https://caniuse.com/mdn-javascript_builtins_uint8array_fromhex).

## Limits of this environment

No way to listen to audio, no phone or camera, no Android device or emulator.
