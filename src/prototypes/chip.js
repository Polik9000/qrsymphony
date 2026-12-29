/* Prototype A — "Pixel Overture": melodic chiptune (NES-style voices)
   C major, 150 BPM. Two band-limited pulse voices (lead with duty sweep + vibrato, fast chord arpeggio),
   a triangle bass and a noise channel. 16 bars: A (8) B (8), played twice with the lead an octave apart. */
const S = 48000, T = 4800, BAR = 16 * T, BARS = 25;           // 150 BPM, one bar = 1.6 s
const { sin, min, PI } = Math;
const SCALE = [0, 2, 4, 5, 7, 9, 11];                           // C major; degree 0 = C2
const CHORDS = '04530434' + '52301530';                         // A: C G Am F C G F G   B: Am Em F C Dm Am F C
const TUNE =
  'j2l2o4n2l2j4' + 'i2l2n4m2l2i4' + 'h2j2m4l2j2h4' + 'h2k2m4l4k2j2' +
  'j2l2o4n2l2j4' + 'i2l2n4p4n4' + 'o2m2k4m2k2h4' + 'i2l2n2p2l8' +
  'm6l2j4h4' + 'l6j2g4j4' + 'm6l2k4h4' + 'l6j2h8' + 'k6m2p4m4' + 'j6m2o4m4' + 'k4m4l4n4' + 'og';
const note = new Int8Array(256), start = new Int16Array(256);
for (let at = 0, k = 0; k < TUNE.length; k += 2)
  for (let from = at, n = parseInt(TUNE[k + 1], 36); n--; at++) note[at] = TUNE.charCodeAt(k) - 97 + 14, start[at] = from;

let audio = 0;
const show = label => document.body.innerHTML =
  '<button style="position:fixed;inset:0;width:100%;border:0;background:#0b0b14;color:#fff;font:9vw sans-serif">' + label;
show('▶ PLAY');

onclick = () => {
  if (audio) { audio.close(); audio = 0; show('▶ PLAY'); return; }
  const ctx = audio = new AudioContext({ sampleRate: S });
  show('■ STOP');
  let i = 0, bar = 0, when = 0, seed = 1;
  let leadInc = 0, leadPhase = 0, leadEnv = 0, leadAge = 0, arpPhase = 0, arpEnv = 0, bassInc = 0, bassPhase = 0, bassEnv = 0;
  let kickEnv = 0, kickPhase = 0, snareEnv = 0, hatEnv = 0, held = 0, root = 0, step = -1, echo = new Float32Array(3 * T), on = 0;
  const inc = d => 65.406 / S * 2 ** ((12 * (d / 7 | 0) + SCALE[d % 7]) / 12);
  const saw = (p, d) => 2 * p - 1 - (p < d ? (p /= d, 2 * p - p * p - 1) : p > 1 - d ? (p = (p - 1) / d, p * p + 2 * p + 1) : 0);
  const pulse = (p, d, duty) => (saw(p, d) - saw((p + duty) % 1, d)) / 2;        // band-limited pulse
  const noise = () => (seed ^= seed << 13, seed ^= seed >>> 17, (seed ^= seed << 5) / 2 ** 31);

  const renderBar = (L, R) => {
    for (let k = 0; k < BAR; k++, i++) {
      if (i % T == 0) {
        step = i / T; const b = step >> 4, q = step & 15, pass = b >> 4;
        on = b < 24; root = +CHORDS[b & 15];
        const s = step & 255;
        if (on && start[s] == s) leadInc = inc(note[s] + (pass ? 0 : -7)), leadEnv = 1, leadAge = 0;
        if (on && b > 7 - 8 * pass) bassInc = inc(root + (q % 4 > 1 ? 7 : 0)), q % 2 == 0 && (bassEnv = 1);
        if (on && b > 3) { if (q % 8 == 0 || q == 10) kickEnv = 1, kickPhase = 0; if (q % 8 == 4) snareEnv = 1; if (q % 2 == 0) hatEnv = q % 4 ? 1 : .5; }
        if (on && q % 2 == 0) arpEnv = 1;
      }
      // lead: pulse, duty sweeps from 50% to 20% as the note ages, vibrato after 150 ms
      leadEnv *= .99997; leadAge++; arpEnv *= .9997; bassEnv *= .99995; kickEnv *= .9993; snareEnv *= .9992; hatEnv *= .996;
      const f = leadInc * (1 + (leadAge > 7200 ? .008 * sin(i * 8e-4) : 0));
      leadPhase = (leadPhase + f) % 1;
      const lead = pulse(leadPhase, f, .5 - .3 * min(1, leadAge / 12000)) * min(1, leadAge / 100) * (.55 + .45 * leadEnv);
      // arpeggio voice: cycles root / third / fifth / octave every 20 ms — the classic "chord on one channel"
      const a = inc(14 + root + [0, 2, 4, 7][i / 960 & 3]);
      arpPhase = (arpPhase + a) % 1;
      const arp = pulse(arpPhase, a, .25) * (.3 + .7 * arpEnv);
      // triangle bass
      bassPhase = (bassPhase + bassInc) % 1;
      const bass = (Math.abs(4 * bassPhase - 2) - 1) * min(1, bassEnv * 4);
      // noise channel: sample-and-hold noise for snare / hat, pitched thump for the kick
      if (i % 4 == 0) held = noise();
      kickPhase += (50 + 180 * kickEnv ** 4) / S;
      const drums = sin(2 * PI * kickPhase) * min(1, kickEnv * 3) * .9 + held * (snareEnv * .5 + hatEnv * .12);
      const e = i % (3 * T), wet = echo[e];
      echo[e] = lead * .3 + wet * .35;
      const fade = on ? 1 : min(1, (BARS * BAR - i) / BAR);
      L[k] = (lead * .26 + arp * .1 + bass * .34 + drums * .42 + wet * .5) * fade;
      R[k] = (lead * .26 + arp * .14 + bass * .34 + drums * .42 + wet * .3) * fade;
    }
  };

  const pumpAudio = () => {
    if (ctx != audio) return;
    const buffer = ctx.createBuffer(2, BAR, S), source = ctx.createBufferSource();
    renderBar(buffer.getChannelData(0), buffer.getChannelData(1));
    source.buffer = buffer; source.connect(ctx.destination);
    source.start(when = when || ctx.currentTime + .1); when += BAR / S;
    ++bar < BARS ? setTimeout(pumpAudio) : source.onended = () => ctx == audio && onclick();
  };
  pumpAudio();
};
