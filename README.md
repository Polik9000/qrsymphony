# qrsymphony

A complete piece of electronic music inside one QR code.

- **`output/`** — the deliverables: `final.png` / `final.svg` (the QR code), `final-url.txt`, `final.html`, `final.wav`,
  `README.md` (start there), `statistics.txt`.
- `src/song.js` — the readable source of the page (synth + score + player); `src/prototypes/` — the two rejected concepts.
- `tools/` — build, render, analysis, QR and browser-test pipeline (`tools/release.py` rebuilds everything in `output/`).
- `experiments/` — the record: prototypes, parameter sweeps, benchmarks, kept snapshots, verification data.
