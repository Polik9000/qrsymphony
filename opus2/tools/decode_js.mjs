// Independent QR decoders running in Node, used as cross-checks on top of zxing-cpp and OpenCV:
//   jsQR       — pure-JavaScript decoder (separate code base)
//   zxing-wasm — WebAssembly build of ZXing-C++
//
//   node tools/decode_js.mjs <image.png>     ->  JSON {jsqr: {...}, zxing_wasm: {...}}
import fs from 'node:fs';
import { PNG } from 'pngjs';
import jsQRmod from 'jsqr';

const jsQR = jsQRmod.default || jsQRmod;
const file = process.argv[2];
const png = PNG.sync.read(fs.readFileSync(file));
const out = {};

try {
  const r = jsQR(new Uint8ClampedArray(png.data.buffer, png.data.byteOffset, png.data.length), png.width, png.height, { inversionAttempts: 'dontInvert' });
  out.jsqr = r ? { text: r.data, version: r.version, chunks: (r.chunks || []).map(c => ({ type: c.type, length: (c.text || c.bytes || '').length })) } : { text: null };
} catch (e) { out.jsqr = { error: String(e) }; }

try {
  const { readBarcodes } = await import('zxing-wasm/reader');
  const res = await readBarcodes(new Uint8Array(fs.readFileSync(file)), { formats: ['QRCode'], tryHarder: true });
  out.zxing_wasm = res.length ? { text: res[0].text, ecLevel: res[0].ecLevel, version: res[0].version, extra: res[0].extra } : { text: null };
} catch (e) { out.zxing_wasm = { error: String(e) }; }

process.stdout.write(JSON.stringify(out));
