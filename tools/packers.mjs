// Runs the third-party JavaScript packers on a minified file, for the benchmark table.
//   node tools/packers.mjs <min.js>   ->  JSON {lzstring_uri, lzstring_b64, regpack, roadroller}
// Each value is the packed *string* (payload only for LZ-string; complete self-extracting JS for the others).
import fs from 'node:fs';
import { createRequire } from 'node:module';
import { execFileSync } from 'node:child_process';

const require = createRequire(import.meta.url);
const file = process.argv[2];
const src = fs.readFileSync(file, 'utf8');
const out = {};

const lz = require('lz-string');
out.lzstring_uri = lz.compressToEncodedURIComponent(src);
out.lzstring_b64 = lz.compressToBase64(src);

try {
  const { cmdRegPack } = require('regpack');
  out.regpack = cmdRegPack(src, { withMath: false, hash2DContext: false, hashWebGLContext: false, hashAudioContext: false, contextVariableName: false,
                                  contextType: 0, reassignVars: false, varsNotReassigned: [], crushGainFactor: 2, crushLengthFactor: 1, crushCopiesFactor: 0,
                                  crushTiebreakerFactor: 1, wrapInSetInterval: false, timeVariableName: '', useES6: true });
} catch (e) { out.regpack_error = String(e).slice(0, 200); }

try {
  const tmp = `experiments/tmp/rr-${process.pid}.js`;
  fs.mkdirSync('experiments/tmp', { recursive: true });
  execFileSync('node', ['node_modules/roadroller/cli.mjs', file, '-O1', '-o', tmp], { stdio: 'pipe' });
  out.roadroller = fs.readFileSync(tmp, 'utf8');
  fs.unlinkSync(tmp);
} catch (e) { out.roadroller_error = String(e).slice(0, 200); }

process.stdout.write(JSON.stringify(out));
