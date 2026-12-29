# Compression and encoding benchmark

Input: the final minified player + synth + score, **4569 bytes** of JavaScript (`experiments/verification/final.min.js`).
Raw sizes: zopfli deflate 2637 B, Brotli(q11) 2432 B, zlib-9 2685 B.

Every row is a **complete, working-format URL**; the metric is the number of QR data bits it needs with the best
possible mix of standard segments (numeric 3.33 bits/char, alphanumeric 5.5, byte 8).
Capacity of one version-40 symbol: L 23648 bits, M 18672 bits.

| Strategy | URL chars | QR bits | % of v40-L | % of v40-M | min version L / M | Comment |
|---|---:|---:|---:|---:|:---:|---|
| 1. plain HTML in the URL (percent-escaped), no compression | 4675 | 37368 | 158.0 | 200.1 | does not fit / does not fit | what a QR 'byte-mode page' normally is |
| 2. Base64 of the HTML (data:text/html;base64,) | 6146 | 49188 | 208.0 | 263.4 | does not fit / does not fit | +33 % for nothing |
| 3. deflate-raw + Base64 + DecompressionStream | 3679 | 29452 | 124.5 | 157.7 | does not fit / does not fit | byte mode: Base64 wastes 2 of every 8 bits |
| 4a. deflate-raw + decimal digits (numeric segment), 'loop' bootstrap | 6568 | 22944 | 97.0 | 122.9 | 40 / does not fit | CHOSEN — Firefox >= 113, also Chrome/Safari |
| 4b. deflate-raw + decimal digits (numeric segment), 'rx' bootstrap | 6562 | 22896 | 96.8 | 122.6 | 40 / does not fit | same reach, needs even-length hex |
| 4c. deflate-raw + decimal digits (numeric segment), 'hex' bootstrap | 6535 | 22680 | 95.9 | 121.5 | 40 / does not fit | needs Uint8Array.fromHex (Firefox >= 133) |
| 5. deflate-raw + base-43 text (alphanumeric segment) | 4187 | 23740 | 100.4 | 127.1 | does not fit / does not fit | decoder alphabet costs more than the denser mode saves |
| 6. Brotli + decimal digits | 6067 | 21251 **(smallest)** | 89.9 | 113.8 | 38 / does not fit | smallest, but Firefox >= 147 only (Jan 2026); not in Chrome 153 -> rejected |
| 7. LZ-string (URI-safe alphabet), payload only — its ~1.3 KB decoder NOT counted | 4619 | 36934 | 156.2 | 197.8 | does not fit / does not fit | already worse before adding the decoder |
| 8. RegPack (regex dictionary packer, self-extracting) | 3825 | 30576 | 129.3 | 163.8 | does not fit / does not fit | text-level packing, byte mode |
| 9. Roadroller (context-mixing packer, self-extracting) | 3725 | 29676 | 125.5 | 158.9 | does not fit / does not fit | strong model, but 6-bit text in byte mode + large decoder |
