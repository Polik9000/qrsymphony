// Code-size experiments on the complete pipeline (the score is always the zopfli raw-deflate size,
// because that — not the minified size — is what ends up in the QR code).
//
//   node tools/optimize.mjs <src.js> [--out best.min.js] [--tries 400]
//
// 1. minifier comparison: terser (several option sets) vs esbuild vs esbuild->terser
// 2. deflate-aware identifier naming: terser lets us supply the identifier generator, so we search
//    over orderings of the name alphabet and keep the one whose output deflates smallest.
import fs from 'node:fs';
import zlib from 'node:zlib';
import { execFileSync } from 'node:child_process';
import { minify } from 'terser';
import * as esbuild from 'esbuild';
import { preprocess } from './build.mjs';

const args = process.argv.slice(2);
const opt = (name, def) => { const i = args.indexOf('--' + name); return i < 0 ? def : args[i + 1]; };
const src = preprocess(fs.readFileSync(args.find(a => !a.startsWith('--')), 'utf8'));
const tries = Number(opt('tries', 400));

const quick = code => zlib.deflateRawSync(Buffer.from(code), { level: 9, memLevel: 9 }).length;   // fast proxy for ranking
function zopfli(code) {                                                                            // exact score
  const tmp = `experiments/tmp/opt-${process.pid}.js`;
  fs.mkdirSync('experiments/tmp', { recursive: true });
  fs.writeFileSync(tmp, code);
  const out = execFileSync('.venv/Scripts/python.exe', ['-c',
    `import sys;sys.path.insert(0,'tools');import qrsym;print(len(qrsym.best_deflate(open(sys.argv[1],'rb').read(),80)))`, tmp], { encoding: 'utf8' });
  fs.unlinkSync(tmp);
  return Number(out.trim());
}

const base = { ecma: 2020, toplevel: true, mangle: { toplevel: true }, format: { comments: false, ascii_only: false, ecma: 2020 } };
const C = { passes: 4, unsafe: true, unsafe_math: true, unsafe_arrows: true, unsafe_methods: true, pure_getters: true, booleans_as_integers: true,
            hoist_props: true, reduce_funcs: true, keep_fargs: false, sequences: true, inline: 3 };
const variants = {
  'terser (project default)': { ...base, compress: C },
  'terser, no function inlining': { ...base, compress: { ...C, inline: 0, reduce_funcs: false } },
  'terser, no reduce_vars': { ...base, compress: { ...C, reduce_vars: false } },
  'terser, no sequences/join_vars': { ...base, compress: { ...C, sequences: false, join_vars: false } },
  'terser, no collapse_vars': { ...base, compress: { ...C, collapse_vars: false } },
  'terser, compress off (mangle only)': { ...base, compress: false },
  'terser, passes=1': { ...base, compress: { ...C, passes: 1 } },
};

const results = [];
let best = null;
for (const [name, o] of Object.entries(variants)) {
  const code = (await minify(src, o)).code;
  const r = { name, min: Buffer.byteLength(code), deflate: zopfli(code), code, options: o };
  results.push(r);
  if (!best || r.deflate < best.deflate) best = r;
}
{
  const es = (await esbuild.transform(src, { minify: true, target: 'es2022', charset: 'utf8', legalComments: 'none' })).code.trim();
  results.push({ name: 'esbuild', min: Buffer.byteLength(es), deflate: zopfli(es), code: es });
  const both = (await minify(es, { ...base, compress: C })).code;
  results.push({ name: 'esbuild -> terser', min: Buffer.byteLength(both), deflate: zopfli(both), code: both, options: { ...base, compress: C }, input: es });
  for (const r of results.slice(-2)) if (r.deflate < best.deflate) best = r;
}
console.log('minifier comparison (bytes minified / bytes zopfli raw deflate):');
for (const r of results) console.log(`  ${r.name.padEnd(38)} ${String(r.min).padStart(5)} / ${r.deflate}${r === best ? '   <- best' : ''}`);

// ---- deflate-aware identifier naming -----------------------------------------------------------
const ALPHA = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ$_';
const REST = ALPHA + '0123456789';
const gen = order => ({ get: n => { let s = order[n % order.length]; n = Math.floor(n / order.length); while (n > 0) { n--; s += REST[n % REST.length]; n = Math.floor(n / REST.length); } return s; } });
let seed = 12345; const rnd = () => (seed = (seed * 1103515245 + 12345) >>> 0) / 4294967296;
const shuffle = a => { a = [...a]; for (let i = a.length - 1; i > 0; i--) { const j = (rnd() * (i + 1)) | 0;[a[i], a[j]] = [a[j], a[i]]; } return a; };
// the search runs on the winning pipeline (same input, same options), only the naming order changes
const withOrder = async order => (await minify(best.input || src, { ...(best.options || variants['terser (project default)']), mangle: { toplevel: true, nth_identifier: gen(order) } })).code;

let bestOrder = [...ALPHA], bestCode = await withOrder(bestOrder), bestQuick = quick(bestCode);
const startQuick = bestQuick;
for (let t = 0; t < tries; t++) {
  // random restarts for the first third, then local swaps around the best ordering
  let order;
  if (t < tries / 3) order = shuffle(ALPHA);
  else { order = [...bestOrder]; const k = 1 + ((rnd() * 3) | 0); for (let s = 0; s < k; s++) { const i = (rnd() * 40) | 0, j = (rnd() * order.length) | 0;[order[i], order[j]] = [order[j], order[i]]; } }
  const code = await withOrder(order), q = quick(code);
  if (q < bestQuick) { bestQuick = q; bestOrder = order; bestCode = code; }
}
const named = { name: `identifier-order search (${tries} tries)`, min: Buffer.byteLength(bestCode), deflate: zopfli(bestCode), code: bestCode };
console.log(`identifier naming search: zlib-9 proxy ${startQuick} -> ${bestQuick}; zopfli ${best.deflate} -> ${named.deflate}  (order: ${bestOrder.join('')})`);
if (named.deflate < best.deflate) best = named;
console.log(`BEST: ${best.name}: ${best.min} bytes minified, ${best.deflate} bytes deflated`);
if (opt('out')) fs.writeFileSync(opt('out'), best.code);
fs.writeFileSync('experiments/minifier.json', JSON.stringify({ results: results.map(({ code, options, input, ...r }) => r), naming: { proxyBefore: startQuick, proxyAfter: bestQuick, deflate: named.deflate, order: bestOrder.join('') }, best: { name: best.name, min: best.min, deflate: best.deflate } }, null, 1));
