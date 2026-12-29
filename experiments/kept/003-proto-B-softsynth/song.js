/* =====================================================================================
   QR SYMPHONY  —  a piece of music that fits in one QR code
   -------------------------------------------------------------------------------------
   Readable source. The build (tools/build.mjs) minifies this file, zopfli-deflates it and
   writes the bytes as one huge decimal number behind a tiny inflate bootstrap.

   How it makes sound: a "float bytebeat". Nothing is stored — every sample is computed from
   the sample counter plus a few oscillator phases, envelope values and filter states.
   One bar at a time is rendered into an AudioBuffer and queued gaplessly, so music starts
   right after the tap and the rest is rendered ahead, faster than real time.

   The piece: D minor, 125 BPM, nine 8-bar sections
     0 Prelude    pad swell, the theme stated slowly on a bell
     1 Groove     kick, bass, hats, the arpeggio opening up
     2 Theme      lead plays the 8-bar question (ends on the dominant, A major)
     3 Theme'     the answer (cadence back to D minor), build-up
     4 Lift       VI-VII-v-i, a rising hook in a higher register
     5 Breakdown  drums out; the motif sequenced down a circle of fifths; riser
     6 Finale     the hook again, lifted a whole tone to E minor (pivot on the C major chord)
     7 Finale'    harmonised in thirds, closing V-i cadence
     8 Coda       bell recalls the motif, ritardando, E major (Picardy) final chord
   ===================================================================================== */

const S = 48000;              // sample rate
const T = 5760;               // samples per sixteenth note  -> 125 BPM
const BAR = 16 * T;           // one bar = one rendered chunk (1.92 s)
const BARS = 75;              // 72 bars of music + room for the ritardando and the reverb tail
const { sin, exp, tanh, min, max, PI } = Math;
const TAU = 2 * PI;

// ------------------------------------------------------------------------------- score
// Everything is written in scale degrees of D natural minor, so chords, arpeggios, sequences
// and the key change are computed instead of stored.  degree 0 = D1, 7 = D2, 21 = D4 ...
const SCALE = [0, 2, 3, 5, 7, 8, 10];

// One character per bar = chord root.  '0'-'6' diatonic triad on that degree,
// 'p'-'v' same roots with the 7th degree raised (gives the major dominant, A / B major),
// 'P'-'V' same roots with the 3rd degree raised (Picardy third: the final major tonic).
const CHORDS =
  '00552266' +   // 0 prelude    Dm . Bb . F . C .
  '0526053t' +   // 1 groove     Dm Bb F C | Dm Bb Gm A
  '0526053t' +   // 2 theme
  '05263t00' +   // 3 theme'     Dm Bb F C | Gm A Dm Dm
  '5640562t' +   // 4 lift       Bb C Am Dm | Bb C F A
  '036251tt' +   // 5 breakdown  Dm Gm C F | Bb Edim A A
  '5640562t' +   // 6 finale     (same degrees, sounding a tone higher)
  '564056t0' +   // 7 finale'    ... | C D B Em
  '560056PP';    // 8 coda       C D Em Em | C D E E

// Melodies: pairs of (pitch, length).  pitch 'a' = D4, one letter per scale step ('.' = rest);
// length in sixteenths, base 36 (g = 16 = a whole bar).
const M1 = 'e3h3j2i4h4', M2 = 'j3h3f2g4h4', M3 = 'g3j3l2k4j4', M4 = 'k3i3g2h4i4', M7 = 'f3h3k2j2i2h4';
const HOOK = 'j6h2j4k4' + 'k6i2k4l4', HOOK1 = HOOK + 'n6l2k4i4' + 'j6i2h8' + HOOK;
const LEAD_TUNES = [
  , ,                                                             // prelude, groove: no lead
  M1 + M2 + M3 + M4 + M1 + M2 + M7 + 'i4g4e8',                    // theme: question
  M1 + M2 + M3 + M4 + M7 + 'i3l3k2j2i2g4' + 'hg',                 // theme: answer
  HOOK1 + 'n6l2n4o4' + 'p6n2l8',                                  // lift
  ,                                                               // breakdown
  HOOK1 + 'n6l2n4o4' + 'p6n2l8',                                  // finale
  HOOK1 + 'p6n2p4n4' + 'og',                                      // finale': closes on the tonic
];
const BELL_TUNES = [
  'e6h6j4i8h8' + 'j6h6f4g8h8' + 'g6j6l4k8j8' + 'k6i6g4h8i8',      // prelude: the theme at half speed
  , , , ,
  'e3h3ja' + 'j8k4j4' + 'd3g3ia' + 'i8j4i4' + 'c3f3ha' + 'h8i4h4' + 'b3e3ga' + 'g8i4l4',   // breakdown
  , ,
  M2 + M4 + M1 + 'hg' + 'j6h6f4' + 'k6i6g4' + 'e4h4j4l4' + 'og',  // coda
];

// Which layers play in each section (bit mask) ...
const KICK = 1, CLAP = 2, HAT = 4, BASS = 8, PAD = 16, ARP = 32, LEAD = 64, BELL = 128, HARMONY = 256, CRASH = 512, BUILD = 1024;
const LAYERS = [144, 61, 639, 1151, 639, 1200, 639, 895, 688, 0];
// ... and how bright it is at its start and end (0-9): drives the pad and arpeggio filters.
const BRIGHT0 = '1255838960', BRIGHT1 = '3557869910';

const SOLO = globalThis.QRS_LAYERS ?? -1;     // analysis only: render a subset of the layers

// Unpack the tunes into one entry per sixteenth: the degree sounding there and where it started.
const STEPS = BARS * 16;
const unpack = tunes => {
  const note = new Int8Array(STEPS).fill(-1), start = new Int16Array(STEPS);
  tunes.map((tune, section) => {
    for (let at = section * 128, k = 0; k < tune.length; k += 2)
      for (let from = at, n = parseInt(tune[k + 1], 36); n--; at++) note[at] = tune.charCodeAt(k) - 76, start[at] = from;
  });
  return [note, start];
};
const [leadNote, leadStart] = unpack(LEAD_TUNES), [bellNote, bellStart] = unpack(BELL_TUNES);

// ------------------------------------------------------------------------------- page
let audio = 0;                                  // the AudioContext while playing
const show = label => document.body.innerHTML =
  '<button style="position:fixed;inset:0;width:100%;border:0;background:#0b0b14;color:#fff;font:9vw sans-serif">' + label;
show('▶ PLAY');

onclick = () => {
  if (audio) { audio.close(); audio = 0; show('▶ PLAY'); return; }      // second click: stop
  const ctx = audio = new AudioContext({ sampleRate: S });
  show('■ STOP');

  // ----------------------------------------------------------------------------- synth state
  let i = 0, bar = 0, when = 0;                 // sample counter, rendered bars, schedule time
  let pos = 0, step = -1, tempo = 1 / T;        // sequencer clock in sixteenths
  let layers = 0, bright = 0, alt = 9, key = 0, root = 0, seed = 1, padCut = 0, padAmp = 0;
  let kickEnv = 0, kickPitch = 0, kickPhase = 0, pump = 0;
  let clapEnv = 0, clapAge = 0, hatEnv = 0, hatDecay = 0, crashEnv = 0, rise = 0;
  let bassInc = 0, bassPhase = 0, bassEnv = 0, bassAmp = 0, bassCut = 0;
  let arpInc = 0, arpPhase = 0, arpPhase2 = 0, arpEnv = 0, arpAmp = 0, arpCut = 0;
  let leadInc = 0, leadTarget = 0, harmInc = 0, harmTarget = 0, leadGate = 0, leadAmp = 0, leadVib = 0, lp1 = 0, lp2 = 0, lp3 = 0, lp4 = 0, lp5 = 0;
  let bellInc = 0, bellPhase = 0, bellEnv = 0, bellAmp = 0, bellIndex = 0;
  const padInc = new Float64Array(12), padPhase = new Float64Array(12).map((_, v) => v * .37 % 1);
  const low = new Float64Array(9), band = new Float64Array(9);            // state-variable filter memories
  const echoL = new Float32Array(3 * T), echoR = new Float32Array(3 * T); // dotted-eighth ping-pong delay
  const REVERB = [1447, 1789, 2137, 2473, 2843, 3181, 3511, 3923];        // delay-line lengths (samples)
  const line = REVERB.map(n => new Float32Array(n)), damp = new Float64Array(8), tap = new Float64Array(8);

  // frequency of a scale degree, as phase increment per sample
  const inc = d => 36.708 / S * 2 ** ((12 * (d / 7 | 0) + SCALE[d % 7] + (d % 7 == alt) + key) / 12);
  // band-limited sawtooth (polyBLEP): p = phase 0..1, d = phase increment
  const saw = (p, d) => 2 * p - 1 - (p < d ? (p /= d, 2 * p - p * p - 1) : p > 1 - d ? (p = (p - 1) / d, p * p + 2 * p + 1) : 0);
  // resonant low-pass (state-variable filter n): f = cutoff coefficient, q = damping
  const lowpass = (n, x, f, q) => (band[n] += f * (x - low[n] - q * band[n]), low[n] += f * band[n]);
  // white noise, deterministic (xorshift32) so every playback is identical
  const noise = () => (seed ^= seed << 13, seed ^= seed >>> 17, (seed ^= seed << 5) / 2 ** 31);

  const renderBar = (L, R) => {
    for (let k = 0; k < BAR; k++, i++) {
      // ========================================================= sequencer: once per sixteenth
      if ((pos | 0) > step) {
        step = pos | 0;
        const b = step >> 4, q = step & 15, section = min(b >> 3, 9), barInSection = b & 7;
        const chord = CHORDS.charCodeAt(min(b, 71));
        root = chord % 16; alt = chord > 96 ? 6 : chord > 64 ? 2 : 9;
        key = section > 5 ? 2 : 0;
        layers = LAYERS[section] & SOLO;
        bright = (+BRIGHT0[section] + (BRIGHT1[section] - BRIGHT0[section]) * (step & 127) / 128) / 9;
        const building = layers & BUILD && barInSection > 5;
        padCut = .02 * 2 ** (5 * bright);
        if (step > 1119) tempo *= .98;                                    // coda: ritardando over the last two bars

        if (layers & KICK && q % 4 == 0 && !(building && barInSection == 7 && q > 4)) kickEnv = kickPitch = pump = 1, kickPhase = 0;
        if (layers & CLAP && q % 8 == 4 || building && barInSection == 7) clapEnv = building ? .2 + q / 26 : 1, clapAge = 0;
        if (layers & HAT) hatEnv = q % 4 == 2 ? 1 : .4, hatDecay = q % 4 == 2 && section > 3 ? .9997 : .998;
        if (layers & CRASH && !(step & 127)) crashEnv = 1;
        rise = building ? ((step & 127) - 96) / 32 : 0;

        if (layers & BASS && q % 4 && (section > 1 || q % 4 == 2))        // groove: off-beats; later: rolling sixteenths
          bassInc = inc((root < 4 ? root + 7 : root) + (q % 8 == 7 ? 7 : 0)), bassEnv = bassCut = 1;
        if (layers & PAD) for (let v = 0; v < 12; v++) {                  // 4 notes x 3 detuned saws, voiced inside one octave
          const n = v / 3 | 0;
          padInc[v] = inc(n < 3 ? 14 + (root + 2 * n) % 7 : section == 5 ? 21 + (root + 6) % 7 : 21 + root) * (1 + (v % 3 - 1) * .006);
        }
        if (layers & ARP) arpInc = inc(21 + root + [0, 2, 4, 7, 4, 2][q % 6]), arpEnv = [1, .5, .5][q % 8 % 3], arpCut = 1;
        leadGate = layers & LEAD && leadNote[step] >= 0;
        if (leadGate) leadTarget = inc(leadNote[step]), harmTarget = inc(leadNote[step] - 2), leadStart[step] == step && (leadVib = 0, leadAmp *= .6);
        if (layers & BELL && bellNote[step] >= 0 && bellStart[step] == step) bellInc = inc(bellNote[step]), bellEnv = bellIndex = 1;
      }
      pos += tempo;

      // ========================================================= drums
      kickEnv *= .99965; kickPitch *= .9988; pump *= .9998;
      kickPhase += (46 + 190 * kickPitch) / S;
      const kick = tanh(3 * sin(TAU * kickPhase) * kickEnv);
      const duck = 1 - .7 * pump;                                         // side-chain: everything breathes with the kick

      const white = noise();
      hatEnv *= hatDecay; crashEnv *= .99998;
      lowpass(5, white, .7, 1);
      const hiss = white - low[5] - band[5];                              // noise high-passed around 6 kHz
      clapEnv *= ++clapAge > 1440 ? .9995 : clapAge % 480 ? .994 : 18;    // three quick bursts 10 ms apart, then a tail
      lowpass(6, white * clapEnv, .2, .45);
      const clap = band[6];                                               // band-passed around 1.5 kHz
      lowpass(7, white * rise * rise, .03 + rise * .5, .35);
      const riser = band[7];                                              // noise sweep before a drop

      // ========================================================= bass: saw + sine through a plucked filter
      bassEnv *= .99992; bassCut *= .9992; bassAmp += (bassEnv - bassAmp) * .02;
      bassPhase = (bassPhase + bassInc) % 1;
      const bass = lowpass(0, saw(bassPhase, bassInc) + .8 * sin(TAU * bassPhase), .04 + .2 * bassCut, .9) * bassAmp;

      // ========================================================= pad: twelve detuned saws, spread left/right
      let padL = 0, padR = 0;
      padAmp += ((layers & PAD ? 1 : 0) - padAmp) * 5e-5;                 // sections fade in and out over ~0.4 s
      if (padAmp > 1e-4) for (let v = 0; v < 12; v++) {
        const x = saw(padPhase[v] = (padPhase[v] + padInc[v]) % 1, padInc[v]) * padAmp;
        v & 1 ? padR += x : padL += x;
      }
      padL = lowpass(1, padL, padCut, .8); padR = lowpass(2, padR, padCut, .8);

      // ========================================================= arpeggio: plucked, two saws
      arpEnv *= .9996; arpCut *= .9993; arpAmp += (arpEnv - arpAmp) * .05;
      arpPhase = (arpPhase + arpInc) % 1; arpPhase2 = (arpPhase2 + arpInc * 1.006) % 1;
      const arp = lowpass(3, saw(arpPhase, arpInc) + saw(arpPhase2, arpInc), .04 + (.08 + .4 * bright) * arpCut, .55) * arpAmp;

      // ========================================================= lead: three saws, glide, delayed vibrato (+ a third below)
      leadInc += (leadTarget - leadInc) * .004; harmInc += (harmTarget - harmInc) * .004;
      leadVib += (1 - leadVib) * 6e-5;
      leadAmp += ((leadGate ? 1 : 0) - leadAmp) * (leadGate ? .004 : .0008);
      const vibrato = 1 + .006 * leadVib * sin(i * 7.2e-4), f = leadInc * vibrato, g = harmInc * vibrato;   // g: a diatonic third lower
      lp1 = (lp1 + f) % 1; lp2 = (lp2 + f * 1.007) % 1; lp3 = (lp3 + f * .993) % 1;
      let lead = saw(lp1, f) + saw(lp2, f) + saw(lp3, f);
      if (layers & HARMONY) lp4 = (lp4 + g) % 1, lp5 = (lp5 + g * 1.006) % 1, lead += .7 * (saw(lp4, g) + saw(lp5, g));
      lead = lowpass(4, lead, min(.9, .1 + f * 19), .6) * leadAmp;

      // ========================================================= bell: two-operator FM, slightly detuned between the ears
      bellEnv *= .99996; bellIndex *= .9998; bellAmp += (bellEnv - bellAmp) * .05;
      bellPhase += bellInc;
      const fm = .3 + 2.2 * bellIndex;
      const bellL = sin(TAU * bellPhase + fm * sin(TAU * bellPhase * 4)) * bellAmp;
      const bellR = sin(TAU * bellPhase * 1.003 + fm * sin(TAU * bellPhase * 4.01)) * bellAmp;

      // ========================================================= mix buses (levels set from measured stems)
      const tone = (arp * .17 + lead * .1) * duck;                        // centre, pumping with the kick
      const padGain = (.04 + .025 * bright) * duck;
      const wideL = padL * padGain + bellL * .18, wideR = padR * padGain + bellR * .18;
      const air = hiss * crashEnv * .4 + riser * .12;                     // crash and riser
      const centre = kick * .8 + bass * .36 + clap * .45 + hiss * hatEnv * .35 + air;

      // ========================================================= effects: ping-pong echo and an 8-line feedback-delay reverb
      const e = i % (3 * T), echoOutL = echoL[e], echoOutR = echoR[e];   // dotted eighth
      echoL[e] = tone * .5 + bellL * .1 + echoOutR * .45; echoR[e] = bellR * .1 + echoOutL * .45;

      const sendL = wideL * .6 + tone * .5 + clap * .25 + air * .8 + echoOutL * .5;
      const sendR = wideR * .6 + tone * .5 + clap * .25 + air * .8 + echoOutR * .5;
      let sum = 0, wetL = 0, wetR = 0;
      for (let j = 0; j < 8; j++) sum += tap[j] = line[j][i % REVERB[j]];
      for (let j = 0; j < 8; j++) {
        damp[j] += .4 * (tap[j] - sum / 4 - damp[j]);                     // Householder feedback + damping
        line[j][i % REVERB[j]] = damp[j] * .85 + (j & 1 ? sendR : sendL);
        j & 1 ? wetR += tap[j] : wetL += tap[j];
      }

      // ========================================================= soft-clip and final fade
      const fade = min(1, (BARS * BAR - i) / BAR);
      L[k] = tanh(centre + tone + wideL + echoOutL + wetL * .2) * fade;
      R[k] = tanh(centre + tone + wideR + echoOutR + wetR * .2) * fade;
    }
  };

  // ----------------------------------------------------------------------------- render-ahead player
  const pumpAudio = () => {
    if (ctx != audio) return;                                             // stopped meanwhile
    const buffer = ctx.createBuffer(2, BAR, S), source = ctx.createBufferSource();
    renderBar(buffer.getChannelData(0), buffer.getChannelData(1));
    source.buffer = buffer;
    source.connect(ctx.destination);
    source.start(when = when || ctx.currentTime + .1);
    when += BAR / S;
    ++bar < BARS ? setTimeout(pumpAudio) : source.onended = () => ctx == audio && onclick();   // the end: back to PLAY
  };
  pumpAudio();
};
