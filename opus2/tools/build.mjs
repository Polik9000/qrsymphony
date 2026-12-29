// Minify a readable candidate into the JavaScript that gets deflated into the QR code.
//
//   node tools/build.mjs <src.js> --out <min.js> [--minifier terser|esbuild|both] [--keep-names]
//
// Pre-processing: the analysis-only hook `globalThis.QRS_LAYERS ?? -1` becomes the constant -1 (so the
// minifier folds it away) and anything between /*DEBUG*/ and /*END*/ is removed.
import fs from 'node:fs';
import { minify } from 'terser';
import * as esbuild from 'esbuild';

export function preprocess(src) {
  return src.replace(/\/\*DEBUG\*\/[\s\S]*?\/\*END\*\//g, '').replace(/globalThis\.QRS_LAYERS\s*\?\?\s*-1/g, '-1');
}

export async function withTerser(src, extra = {}) {
  const r = await minify(preprocess(src), {
    ecma: 2020, toplevel: true,
    compress: { passes: 4, unsafe: true, unsafe_math: true, unsafe_arrows: true, unsafe_methods: true, pure_getters: true,
                booleans_as_integers: true, hoist_props: true, reduce_funcs: true, keep_fargs: false, sequences: true,
                inline: extra.inline ?? 3, ...(extra.compress || {}) },
    mangle: { toplevel: true },
    format: { comments: false, ascii_only: false, semicolons: true, ecma: 2020 },
  });
  return r.code;
}

export async function withEsbuild(src) {
  const r = await esbuild.transform(preprocess(src), { minify: true, target: 'es2022', charset: 'utf8', legalComments: 'none' });
  return r.code.trim();
}

if (process.argv[1] && import.meta.url.endsWith(process.argv[1].replace(/\\/g, '/').split('/').pop())) {
  const args = process.argv.slice(2);
  const opt = (name, def) => { const i = args.indexOf('--' + name); return i < 0 ? def : args[i + 1]; };
  const file = args.find(a => !a.startsWith('--'));
  const src = fs.readFileSync(file, 'utf8');
  // Default chain: esbuild, then terser on its output.  tools/optimize.mjs measured this to deflate smallest
  // (terser alone and esbuild alone are available for comparison).
  const which = opt('minifier', 'chain');
  const out = {};
  if (which === 'chain') out.chain = await withTerser(await withEsbuild(src));
  if (which === 'terser') out.terser = await withTerser(src);
  if (which === 'esbuild') out.esbuild = await withEsbuild(src);
  if (opt('out')) fs.writeFileSync(opt('out'), out[which]);
  console.log(JSON.stringify({ source_bytes: Buffer.byteLength(src), ...Object.fromEntries(Object.entries(out).map(([k, v]) => [k + '_bytes', Buffer.byteLength(v)])), chosen: which }));
}
