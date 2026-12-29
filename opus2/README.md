# qrsymphony / opus2

The second QR piece: *Allegro in G* for fortepiano, strings and flute — a classical sonata movement inside one QR code.
It sits next to the first, electronic piece (`../output/`), which is left exactly as it was.

- **`output/`** — the deliverables: `final.png` / `final.svg` (the QR code), `final-url.txt`, `final.html`, `final.wav`,
  `prototype-classical.wav`, `prototype-vocal.wav`, `README.md` (start there), `statistics.txt`.
- `src/scores/allegro.py` — the music, in readable notation; `src/scores/proto_*.py` — the two prototypes;
  `src/engine.js` — instruments, continuo player and page; `src/engine_prototypes.js` — the earlier engine with the voices.
- `tools/` — composer (`compose.py`), proof-reader (`lint_score.py`), build, render, analysis, models, QR and browser tests.
- `experiments/` — the record: prototypes, sweeps, the decision, the optimisation rounds, verification data (`README.md`).

Shares `../.venv` and `../node_modules` with the first project (read-only use).
