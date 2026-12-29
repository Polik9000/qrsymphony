// Renders a candidate to WAV by running its JavaScript *unmodified* inside node:vm with a mock
// browser (document + Web Audio).  The mock records every AudioBuffer the code schedules, so the WAV
// is exactly what the page would hand to the browser's audio output.
//
//   node tools/render.mjs <file.js | --url url.txt> --out out.wav [--float out32.wav] [--json meta.json]
//                         [--layers <mask>] [--seed n] [--rate 48000] [--quiet]
//
// Player contract every candidate follows: the script assigns a global `onclick`; calling it starts
// playback by scheduling AudioBufferSourceNodes on an AudioContext; a second click stops.
import vm from 'node:vm';
import fs from 'node:fs';
import zlib from 'node:zlib';
import { performance } from 'node:perf_hooks';

export function jsFromUrl(url) {
  // Same steps as the browser bootstrap: trailing digits -> BigInt -> big-endian bytes -> inflate.
  const m = /^data:text\/html,(<.*>)(\d+)$/s.exec(url.trim());
  if (!m) throw new Error('not a QR Symphony URL');
  let n = BigInt(m[2]); const bytes = [];
  for (; n; n /= 256n) bytes.unshift(Number(n & 255n));
  return zlib.inflateRawSync(Buffer.from(bytes)).toString('utf8');
}

function seeded(seed) {           // mulberry32 — deterministic stand-in for Math.random in tests
  let a = seed >>> 0;
  return () => { a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}

export function run(code, { layers = -1, seed = 12345, deviceRate = 48000, maxTimers = 100000, clicks = 1, fast = false, notes = false, dry = false } = {}) {
  const scheduled = [];           // {t, buffer, node}
  const contexts = [];
  const timers = [];
  const log = [];
  let now = 0, timerId = 0, renderMs = 0;

  class AudioBuffer {
    constructor(ch, len, rate) { this.numberOfChannels = ch; this.length = len; this.sampleRate = rate; this.duration = len / rate; this._d = Array.from({ length: ch }, () => new Float32Array(len)); }
    getChannelData(c) { return this._d[c]; }
    copyToChannel(src, c, off = 0) { this._d[c].set(src, off); }
  }
  const node = (extra = {}) => ({ connect(dest) { return dest; }, disconnect() {}, ...extra });
  class AudioContext {
    constructor(o = {}) { this.sampleRate = o.sampleRate || deviceRate; this.state = 'running'; this.destination = node(); this.created = now; contexts.push(this); }
    get currentTime() { return now; }
    createBuffer(c, l, r) { return new AudioBuffer(c, l, r); }
    createBufferSource() { const ctx = this; return node({ buffer: null, onended: null, start(t = 0) { scheduled.push({ t: Math.max(t, now), buffer: this.buffer, node: this, ctx }); }, stop() { this.stopped = true; } }); }
    createGain() { return node({ gain: { value: 1 } }); }
    suspend() { this.state = 'suspended'; return Promise.resolve(); }
    resume() { this.state = 'running'; return Promise.resolve(); }
    close() { this.state = 'closed'; return Promise.resolve(); }
  }
  const element = () => new Proxy({ style: {}, innerHTML: '', textContent: '' }, { get: (o, k) => (k in o ? o[k] : (o[k] = typeof k === 'string' && /^(append|remove|add|set|focus|blur)/.test(k) ? () => {} : undefined)), set: (o, k, v) => { o[k] = v; return true; } });
  const body = element();
  const sandbox = {
    document: { body, title: '', documentElement: element(), getElementById: () => body, querySelector: () => body, createElement: element },
    AudioContext, webkitAudioContext: AudioContext, AudioBuffer,
    setTimeout: (fn, ms = 0) => { timers.push({ id: ++timerId, fn, at: ms }); return timerId; },
    clearTimeout: id => { const i = timers.findIndex(t => t.id === id); if (i >= 0) timers.splice(i, 1); },
    performance: { now: () => performance.now() },
    console: { log: (...a) => log.push(a.join(' ')), error: (...a) => log.push('ERR ' + a.join(' ')) },
    Math: Object.create(Math), Float32Array, Float64Array, Int8Array, Uint8Array, Int16Array, Int32Array, Array, Object, String, Number, BigInt, JSON, Promise, Date,
    navigator: { userAgent: 'node-mock' }, location: { href: 'data:text/html,', reload() {} },
    QRS_LAYERS: layers,
    QRS_NOTES: notes ? [] : undefined,      // opus 2: every sounding note is logged here by the engine's DEBUG hook
    QRS_DRY: dry ? 1 : 0,                   // opus 2: render without the hall (for pitch measurements)
  };
  sandbox.Math.random = seeded(seed);
  sandbox.window = sandbox; sandbox.self = sandbox; sandbox.globalThis = sandbox;
  const ctx = vm.createContext(sandbox);
  // --fast wraps the script in a function so its top-level bindings become closure variables (several times
  // quicker inside node:vm).  Final verification always runs the code unwrapped, exactly as the browser evals it.
  vm.runInContext(fast ? `(function(){${code}${String.fromCharCode(10)}})()` : code, ctx, { filename: 'candidate.js' });
  const uiBefore = String(body.innerHTML);
  if (typeof sandbox.onclick !== 'function') throw new Error('candidate did not assign a global onclick handler');

  const pump = () => {
    let n = 0;
    while (timers.length) {
      if (++n > maxTimers) throw new Error('timer loop did not terminate');
      const t = timers.shift();
      const t0 = performance.now(); t.fn(); renderMs += performance.now() - t0;
    }
  };
  const t0 = performance.now(); sandbox.onclick({ type: 'click', target: body }); renderMs += performance.now() - t0;
  const firstCallMs = renderMs;
  pump();
  const uiPlaying = String(body.innerHTML);

  // Assemble the scheduled buffers on a timeline.
  const sched = scheduled.slice().sort((a, b) => a.t - b.t);
  if (!sched.length) throw new Error('nothing was scheduled');
  const rate = sched[0].buffer.sampleRate;
  const origin = sched[0].t;
  const end = Math.max(...sched.map(s => s.t + s.buffer.duration));
  const frames = Math.round((end - origin) * rate);
  const ch = [new Float32Array(frames), new Float32Array(frames)];
  let maxGap = 0, overlaps = 0, cursor = 0;
  for (const s of sched) {
    const at = Math.round((s.t - origin) * rate);
    maxGap = Math.max(maxGap, Math.abs(at - cursor)); if (at < cursor) overlaps++;
    for (let c = 0; c < 2; c++) { const src = s.buffer.getChannelData(Math.min(c, s.buffer.numberOfChannels - 1)); for (let i = 0; i < src.length; i++) ch[c][at + i] += src[i]; }
    cursor = at + s.buffer.length;
  }

  // Let the song finish: advance the clock and fire onended in order, then test stop/replay.
  now = end + 0.01;
  for (const s of sched) if (typeof s.node.onended === 'function') s.node.onended({});
  pump();
  const uiEnded = String(body.innerHTML);
  let replay = null;
  if (clicks > 1) {
    const before = scheduled.length;
    sandbox.onclick({ type: 'click', target: body }); pump();
    replay = { scheduledAgain: scheduled.length - before, contexts: contexts.length, states: contexts.map(c => c.state) };
  }
  return { ch, rate, origin, frames, duration: frames / rate, chunks: sched.length, maxGap, overlaps, renderMs, firstCallMs,
           realtimeFactor: (frames / rate) / (renderMs / 1000), contextRate: contexts[0]?.sampleRate, contexts: contexts.length,
           ui: { before: uiBefore, playing: uiPlaying, ended: uiEnded }, title: sandbox.document.title, log, replay,
           notes: sandbox.QRS_NOTES, decoded: sandbox.QRS_DECODED };
}

export function wavPcm16(ch, rate) {
  const n = ch[0].length, buf = Buffer.alloc(44 + n * 4);
  buf.write('RIFF', 0); buf.writeUInt32LE(36 + n * 4, 4); buf.write('WAVEfmt ', 8); buf.writeUInt32LE(16, 16); buf.writeUInt16LE(1, 20);
  buf.writeUInt16LE(2, 22); buf.writeUInt32LE(rate, 24); buf.writeUInt32LE(rate * 4, 28); buf.writeUInt16LE(4, 32); buf.writeUInt16LE(16, 34);
  buf.write('data', 36); buf.writeUInt32LE(n * 4, 40);
  let clipped = 0;
  for (let i = 0, o = 44; i < n; i++) for (let c = 0; c < 2; c++, o += 2) {
    let v = ch[c][i]; if (v > 1 || v < -1) clipped++;
    v = Math.max(-1, Math.min(1, v)); buf.writeInt16LE(Math.round(v * 32767), o);
  }
  return { buf, clipped };
}

export function wavFloat32(ch, rate) {
  const n = ch[0].length, buf = Buffer.alloc(44 + n * 8);
  buf.write('RIFF', 0); buf.writeUInt32LE(36 + n * 8, 4); buf.write('WAVEfmt ', 8); buf.writeUInt32LE(16, 16); buf.writeUInt16LE(3, 20);
  buf.writeUInt16LE(2, 22); buf.writeUInt32LE(rate, 24); buf.writeUInt32LE(rate * 8, 28); buf.writeUInt16LE(8, 32); buf.writeUInt16LE(32, 34);
  buf.write('data', 36); buf.writeUInt32LE(n * 8, 40);
  for (let i = 0, o = 44; i < n; i++) for (let c = 0; c < 2; c++, o += 4) buf.writeFloatLE(ch[c][i], o);
  return buf;
}

// ---------------------------------------------------------------------------------- CLI
if (process.argv[1] && import.meta.url.endsWith(process.argv[1].replace(/\\/g, '/').split('/').pop())) {
  const args = process.argv.slice(2);
  const opt = (name, def) => { const i = args.indexOf('--' + name); return i < 0 ? def : args[i + 1]; };
  const flag = name => args.includes('--' + name);
  let code;
  if (opt('url')) code = jsFromUrl(fs.readFileSync(opt('url'), 'utf8'));
  else code = fs.readFileSync(args.find(a => !a.startsWith('--')), 'utf8');
  const r = run(code, { layers: Number(opt('layers', -1)), seed: Number(opt('seed', 12345)), deviceRate: Number(opt('rate', 48000)), clicks: flag('replay') ? 2 : 1, fast: flag('fast'),
                        notes: !!opt('notes'), dry: flag('dry') });
  // opus 2: --notes file.json writes what the engine decoded (written parts) and every note it actually sounded
  if (opt('notes')) fs.writeFileSync(opt('notes'), JSON.stringify({
    written: r.decoded ? r.decoded.parts.map(p => Object.entries(p).map(([t, n]) => [+t, ...n])) : null,
    bass: r.decoded ? Array.from(r.decoded.bass, x => x ?? null) : null, chord: r.decoded ? Array.from(r.decoded.chord, x => x ?? null) : null,
    sounded: r.notes }));
  let peak = 0; for (const c of r.ch) for (let i = 0; i < c.length; i++) { const a = Math.abs(c[i]); if (a > peak) peak = a; }
  const meta = { rate: r.rate, contextRate: r.contextRate, frames: r.frames, duration: +r.duration.toFixed(4), chunks: r.chunks, maxGapFrames: r.maxGap, overlaps: r.overlaps,
                 renderMs: Math.round(r.renderMs), firstCallMs: +r.firstCallMs.toFixed(1), realtimeFactor: +r.realtimeFactor.toFixed(1), peak: +peak.toFixed(5),
                 ui: r.ui, title: r.title, log: r.log, replay: r.replay, codeBytes: Buffer.byteLength(code) };
  if (opt('out')) { const w = wavPcm16(r.ch, r.rate); fs.writeFileSync(opt('out'), w.buf); meta.clippedSamples16 = w.clipped; }
  if (opt('float')) fs.writeFileSync(opt('float'), wavFloat32(r.ch, r.rate));
  if (opt('json')) fs.writeFileSync(opt('json'), JSON.stringify(meta, null, 2));
  if (!flag('quiet')) console.log(JSON.stringify(meta));
}
