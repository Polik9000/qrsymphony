/* =====================================================================================
   QR OPUS 2  —  a small orchestra, a singer and a score that fit in one QR code
   -------------------------------------------------------------------------------------
   Readable source. tools/compose.py writes the music into the SCORE block below,
   tools/build.mjs minifies the file, zopfli deflates it and the bytes are written as one
   decimal number behind a tiny inflate bootstrap.

   Nothing is recorded or sampled. The page holds
     - a score in 18th-century shorthand: melodic lines and a FIGURED BASS (a bass line with
       numbers that name the chord above each note),
     - a continuo player that works the figures out into inner voices and accompaniment patterns,
     - instruments that turn every note into sound:
         fortepiano / pizzicato  two vibrating strings per key (Karplus-Strong delay lines)
         strings, flute          band-limited sawtooth waves with vibrato through resonant filters
         soprano, choir          the same wave through four vocal-tract resonances (formants);
                                 moving the formants gives the vowels and the soft consonants
     - a concert hall (eight feedback delay lines).
   ===================================================================================== */

/*SCORE*/
const TITLE = "Jubilate", TEMPO = 66, TONIC = 14, MODE = 0;
const PARTS = [
  "r@@Nhv@v@vNvhvCvx>vxSvSSvx>w$v{@w%vSvPw*rxTw!vyAvy@vzRvgw*vydw!vd",
  "D@Scv@v@vSvcvAvAvSvRQvAw$v?w%vQvRw*Rw!v?v@vQvcw*vew!vc",
  "B@Scv@v@vSvcvAv@vSvQPv?w$v@w%vRvew*w!v?v@vQvew*vbw!vc",
  "@@Rdv@v@vRvdv@vAvQvPQv@w$v@w%vQvdw*w!v?v@vQvcw*vdw!vd"
];
const VOICES = "5103a3520384530386500397210333220334230336200337200237";
const SECTIONS = "200ds8804000f570200e7760200e7542200e7326";
const LYRICS = "ju bi la te ju bi la te a le lu ja a le lu ja a me";
/*END*/

const S = 48000;                    // sample rate
const CHUNK = 65536;                // samples per rendered buffer (1.4 s)
const RING = 1 << 20, WRAP = RING - 1;
const { sin, min, max, exp, tanh, PI } = Math;
const SOLO = globalThis.QRS_LAYERS ?? -1;       // analysis only: render a subset of the voices

// ------------------------------------------------------------------------------- reading the score
// A part is a string, one character per note:  value = duration index * 9 + (scale steps from the previous note + 4).
// Writing steps instead of pitches means a sequence, an imitation or a transposed reprise is the *same text*
// again, which the DEFLATE compression of the page then stores only once.
const SCALES = [[0, 2, 4, 5, 7, 9, 11], [0, 2, 3, 5, 7, 8, 11]];        // major, harmonic minor
const DURATIONS = [1, 2, 3, 4, 6, 8, 12, 16];                           // in sixteenths
const FIGURES = ['24', '25', '35', '246', '245', '235', '135'];         // chord notes above the bass, in scale steps:
                                                                        // 5/3 (plain triad), 6, 6/4, 7, 6/5, 4/3, 2
const bass = [], chord = [];        // for every sixteenth: the bass note, and the chord as a set of pitch classes (bit mask)
const parts = PARTS.map((text, part) => {
  const notes = [];
  let t = 0, degree = 28, tonic = TONIC, mode = MODE;
  let octave = 0, accidental = 0, flags = 0, figure = 0, passing = 0, newKey = 0, harmony = 0;
  const pitch = d => tonic + 12 * (d / 7 | 0) + SCALES[mode][d % 7];
  for (const letter of text) {
    const v = letter.charCodeAt() - 33;
    if (newKey) {                                                       // change of key: degree v % 9 of the old scale becomes the tonic
      tonic += SCALES[mode][v % 9] - 12; degree += 7 - v % 9; mode = v / 9 | 0; newKey = 0;
    } else if (v < 72) {                                                // a note
      degree += v % 9 - 4 + octave;
      const p = pitch(degree) + accidental, n = DURATIONS[v / 9 | 0];
      notes[t] = [p, n, flags, pitch(degree + 1) - pitch(degree)];      // (the last entry: the step above, for trills)
      if (!part) {                                                      // part 0 is the figured bass: work out its chords
        if (!passing) { harmony = 1 << p % 12; for (const step of FIGURES[figure]) harmony |= 1 << pitch(degree + +step) % 12; }
        for (let k = 0; k < n; k++) bass[t + k] = p, chord[t + k] = harmony;
      }
      t += n; octave = accidental = flags = figure = passing = 0;
    } else if (v < 80) t += DURATIONS[v - 72];                          // a rest
    else if (v < 82) octave += v > 80 ? -7 : 7;                         // the next note an octave higher / lower
    else if (v < 84) accidental = v > 82 ? -1 : 1;                      // sharp / flat
    else if (v < 86) flags |= v - 83;                                   // 1 = trill, 2 = staccato (for a singer: a new syllable)
    else if (v < 87) newKey = 1;
    else if (v < 93) figure = v - 86;
    else passing = 1;                                                   // passing bass note: the chord stays
  }
  return notes;
});
/*DEBUG*/ globalThis.QRS_DECODED = { parts, bass, chord }; /*END*/

// Voices: who plays what.  Six base-36 digits each: instrument, role, rhythm pattern, register, level, seat (left-right).
//   role 0-3: plays that written part;  4: broken chords up from the bass (Alberti);  5-7: first/second/third chord note
//   under the melody (inner voices);  8: the bass note itself in the given rhythm.
// Sections: eight characters each: length in bars, active voices (4 base-36 digits), dynamics at start and end, closing ritardando.
const voices = VOICES.match(/.{6}/g).map(v => [...v].map(c => parseInt(c, 36)));
const sections = SECTIONS.match(/.{8}/g);
const lyrics = LYRICS.split(' ');
const PATTERNS = [0, 1, 257, 4369, 21845, 65535, 17476, 4112, 0];       // held, per bar, halves, quarters, eighths, sixteenths,
                                                                        // off-beat eighths, beats 2 and 4, 8 = with the singer's syllables
const count = n => n.toString(2).split(1).length - 1;                   // number of set bits

// Instruments.  kind 0 (struck or plucked strings): [0, hammer hardness, sustain, level]
//               kind 1 (bowed, blown) and 2 (sung): [kind, voices in unison, detune, vibrato depth, attack, release (samples),
//                 breath or bow noise, level, brightness of the raw wave, then for every resonant filter: Hz, multiple of the
//                 note's frequency, damping
//                 (damping > 0: low-pass in series;  < 0: a body resonance beside the main path)]
const INSTRUMENTS = [
  [0, 1, 1, .5],                                                        // 0 fortepiano
  [0, .4, .22, .6],                                                     // 1 pizzicato
  [1, 4, .004, .004, 1500, 1800, .02, .1, .18, 1000, 3, .6, 290, 0, -.5, 480, 0, -.45],               // 2 string section: low-pass + two body resonances
  [1, 1, .0005, .003, 1600, 3000, .06, .36, 1, 0, 1.5, .7],              // 3 flute
  [2, 1, .001, .026, 2200, 1800, .03, .08, .25, 0, 0, .11, 0, 0, .085, 0, 0, .05, 3400, 0, -.1], // 4 soprano: three formants from PHONEMES + the singer's ring
  [2, 3, .009, .018, 3000, 5000, .03, .04, .25, 0, 0, .11, 0, 0, .085, 0, 0, .05, 3400, 0, -.1]  // 5 choir
];
// The sounds a singer can make: formant frequencies F1 F2 F3 (Hz), loudness of the voice, loudness of the hiss.
// Vowels are held; a consonant is a brief visit to its row on the way to the vowel (lips or tongue closing = low
// first formant and a quiet or silent voice; s, t and k are made of noise instead of voice).
const PHONEMES = {
  a: [800, 1150, 2900, 1, 0], e: [400, 2000, 2800, 1, 0], i: [280, 2200, 2950, 1, 0], o: [450, 800, 2830, 1, 0], u: [325, 700, 2700, 1, 0],
  l: [360, 1300, 2700, .4, 0], j: [280, 2200, 2950, .5, 0], m: [250, 1100, 2400, .3, 0], n: [250, 1500, 2500, .3, 0], r: [420, 1300, 1700, .3, 0],
  b: [250, 900, 2300, .03, 0], d: [250, 1700, 2600, .03, 0], t: [300, 1700, 2600, 0, .5], k: [300, 2000, 2400, 0, .4], s: [300, 1700, 2600, 0, 1]
};

// ------------------------------------------------------------------------------- page
let audio = 0;                                  // the AudioContext while playing
const show = label => document.body.innerHTML =
  '<button style="position:fixed;inset:0;width:100%;background:#211;color:#fec;font:9vw serif">' + label;
show('▶ PLAY');
document.title = TITLE;

onclick = () => {
  if (audio) { audio.close(); audio = 0; show('▶ PLAY'); return; }      // second click: stop
  const ctx = audio = new AudioContext({ sampleRate: S });
  show('■ STOP');

  // ----------------------------------------------------------------------------- state
  let i = 0, when = 0, seed = 1;                // samples rendered, schedule time, random state
  let tick = 0, pos = 0, stride = S * 15 / TEMPO, end = 0;                // next sixteenth, its sample position and length; end of the piece
  let section = -1, sectionStart = 0, sectionEnd = 0, active = 0, loud = 0, slow = 1, syllable = 0, tune = 60;
  const mixL = new Float32Array(RING), mixR = new Float32Array(RING);     // every note is added in here
  const last = [], sung = [];                   // per voice: previous frequency, previous vowel
  const HALL = [733, 1019, 1361, 1657, 1973, 2281, 2609, 2887];           // reverb delay lines (samples)
  const line = HALL.map(n => new Float32Array(n)), damp = new Float64Array(8), tap = new Float64Array(8);
  let dcL = 0, dcR = 0;

  // white noise, deterministic (xorshift32) so every playback is identical
  const noise = () => (seed ^= seed << 13, seed ^= seed >>> 17, (seed ^= seed << 5) / 2 ** 31);
  // band-limited sawtooth (polyBLEP): p = phase 0..1, d = phase increment
  const saw = (p, d) => 2 * p - 1 - (p < d ? (p /= d, 2 * p - p * p - 1) : p > 1 - d ? (p = (p - 1) / d, p * p + 2 * p + 1) : 0);

  // ----------------------------------------------------------------------------- struck / plucked strings
  // Karplus-Strong: a delay line one period long, fed back through a gentle low-pass. Two strings per key, a cent apart.
  const pluck = (row, start, length, hz, touch, amp, pan) => {
    for (let string = 2; string--;) {
      const period = S / hz * (1 + (string - .5) * .0012);
      const soften = min(.5, 3.4e4 / hz / hz);                          // loop low-pass: less of it for high notes, or they die at once
      const n = period - soften - .1 | 0, fraction = period - soften - n, allpass = (1 - fraction) / (1 + fraction);
      const delay = new Float32Array(n), contact = n / (3 + 9 * touch * row[1]);     // a harder hammer touches the string more briefly
      for (let k = 0; k < n; k++) delay[k] = (k < contact ? sin(PI * k / contact) : 0) + .08 * noise();
      const loss = exp(-1 / (9.7 * row[2] * hz ** .5));                 // how long the string rings
      let before = 0, apIn = 0, apOut = 0, fade = 1;
      for (let k = 0, j = 0; k < length + 15e3; k++) {
        const x = delay[j], y = (x + soften * (before - x)) * loss;
        before = x;
        delay[j] = apOut = allpass * (y - apOut) + apIn; apIn = y;      // all-pass: the fractional part of the period (tuning)
        if (++j == n) j = 0;
        if (k > length) fade *= .9996;                                  // key released: the damper falls
        const out = x * fade * touch * amp * row[3], w = start + k & WRAP;
        mixL[w] += out * (1 - pan + string * .2 - .1); mixR[w] += out * (pan - string * .2 + .1);
      }
    }
  };

  // ----------------------------------------------------------------------------- bowed, blown and sung notes
  // from: frequency to glide in from (legato);  sounds: [phoneme before, consonant, vowel] for singers
  const sustain = (row, start, length, hz, from, amp, pan, sounds) => {
    const stages = (row.length - 9) / 3, size = min(1, .72 + hz / 1400);          // lower voices: a longer vocal tract
    for (let u = row[1]; u--;) {                                                  // every player of a section on their own ...
      const low = [0, 0, 0, 0], band = [0, 0, 0, 0];
      const rate = (5.3 + .6 * noise()) * 2 * PI / S, lag = 9 * noise(), tuning = 1 + row[2] * noise();
      const seat = min(1, max(0, pan + (u - (row[1] - 1) / 2) * .2));
      const begin = start + (u ? 2e5 * row[2] * noise() : 0) | 0;                 // ... not quite together, not quite in tune
      const shape = sounds ? [...PHONEMES[sounds[0]]] : 0;
      let phase = .5 + .5 * noise(), glide = from / hz - 1, drift = 0, flutter = 0, level = 0, breath = 5, source = 0, bow = 1, hiss = 0, dull = 0;
      for (let k = 0; k < length + 6 * row[5]; k++) {
        glide *= sounds ? .9993 : .998; breath *= .999; bow *= .9997;
        drift += (noise() - drift) * .0004; flutter += (noise() - flutter) * .005;  // slow wander and quick unsteadiness of every player
        const wobble = min(1, k / 12e3) * sin(k * rate + lag);                    // vibrato sets in after the note has begun
        const step = hz * tuning * (1 + glide) * (1 + row[3] * wobble + row[2] * (150 * drift + 60 * flutter)) / S;
        phase = (phase + step) % 1;
        source += (saw(phase, step) + row[6] * noise() * (1 + breath) - source) * row[8];   // the wave, plus breath / bow noise (more at the start), dulled
        let x = source, ring = 0, gain = 1 + .08 * wobble + 9 * drift;            // the tone is never perfectly steady
        if (sounds) {                                                             // singer: move the formants to the consonant, then the vowel
          const goal = PHONEMES[sounds[k < 3000 && sounds[1] ? 1 : 2]], air = noise();
          for (let f = 0; f < 5; f++) shape[f] += (goal[f] - shape[f]) * .0015;
          gain *= shape[3];
          dull += (air - dull) * .5; hiss = (air - dull) * shape[4] * 2;          // s, t, k: high-passed noise
        }
        for (let f = 0; f < stages; f++) {
          let cut = row[9 + 3 * f] + row[10 + 3 * f] * hz;
          const q = row[11 + 3 * f];
          if (sounds && f < 3) cut = max(shape[f], f ? 0 : hz) * size;            // (a soprano opens the first formant up to the pitch she sings)
          cut = min(.9, cut * 1.31e-4);
          if (q > 0) band[f] += cut * (x - low[f] - q * band[f]), x = low[f] += cut * band[f];               // in series: resonant low-pass
          else band[f] += cut * (source - low[f] + q * band[f]), low[f] += cut * band[f], ring += band[f];   // beside it: a resonance of the body
        }
        level += ((k < length ? sounds ? 1 : .65 + .35 * bow : 0) - level) / (k < length ? row[4] : row[5]);    // attack (with a slight accent), release
        const out = ((x + ring) * level * gain + hiss) * amp * row[7], w = begin + k & WRAP;
        mixL[w] += out * (1 - seat); mixR[w] += out * seat;
      }
    }
  };

  // ----------------------------------------------------------------------------- the continuo player and conductor
  // the k-th chord note above (dir 1) or below (dir -1) a pitch, in the harmony sounding at sixteenth t
  const chordNote = (t, p, k, dir) => { for (; k--;) do p += dir; while (!(chord[t] >> p % 12 & 1)); return p; };
  // does an accompaniment voice with this rhythm pattern start a note at sixteenth t?
  const starts = (t, pattern) => chord[t] && (PATTERNS[pattern] >> t % 16 & 1 || chord[t] != chord[t - 1] || bass[t] != bass[t - 1] ||
                                              pattern > 7 && parts[1][t] && parts[1][t][2] & 2);

  const perform = t => {
    while (t >= sectionEnd) {                                           // next section: who plays, how loud
      if (!sections[++section]) return end = pos + 3.5 * S;             // the score is over: leave time for the hall to ring out
      sectionStart = sectionEnd; sectionEnd += 16 * parseInt(sections[section][0], 36);
      active = parseInt(sections[section].slice(1, 5), 36) & SOLO;
    }
    const text = sections[section], along = (t - sectionStart) / (sectionEnd - sectionStart);
    loud = (2 + +text[5] + (text[6] - text[5]) * along) / 11;           // dynamics: 0 = pp ... 9 = ff, gliding from start to end
    slow = 1 + text[7] * .07 * max(0, (t - sectionEnd + 9) / 8) ** 2;   // ritardando over the last half bar
    const touch = loud * (t % 16 ? t % 4 ? .88 : 1 : 1.12);             // strong and weak sixteenths of the bar
    const melody = parts[1][t];
    if (melody) tune = melody[0], syllable += melody[2] >> 1;
    voices.map(([instrument, role, pattern, register, level, seat], v) => {
      if (!(active >> v & 1)) return;
      let pitch, length, flags = 0, step = 0, short = 0;
      const written = parts[role] && parts[role][t];
      if (written) [pitch, length, flags, step] = written, pitch += 12 * (register - 3), short = flags & 2 && !lyrics[1];   // (staccato only where nobody sings)
      else if (role > 3 && starts(t, pattern)) {
        pitch = role > 4 && role < 8 ? chordNote(t, min(tune, 43 + 6 * register), role - 4, -1)       // inner voice under the melody
          : chordNote(t, bass[t] + 12 * (register - 3),                                                // broken chord up from the bass:
                      role > 4 ? 0 : [0, count(chord[t]) - 1, 1, count(chord[t]) - 1][count(PATTERNS[pattern] & (1 << t % 16) - 1) % 4], 1);   // low, top, middle, top
        for (length = 1; !starts(t + length, pattern) && chord[t + length]; length++);
        short = pattern > 2 && pattern < 8;                             // rhythmic accompaniment is played short
        flags = pattern > 7 ? 2 : 0;
      } else return;
      const row = INSTRUMENTS[instrument], samples = length * stride, pan = seat / 10;
      const amp = level / 10 * (1 + .1 * noise()), hz = 440 * 2 ** ((pitch - 69) / 12);
      const begin = pos + 200 * noise() + 300 | 0;                      // nobody plays exactly together
      /*DEBUG*/ globalThis.QRS_NOTES && QRS_NOTES.push([v, t, length, pitch, +touch.toFixed(3), begin, flags, samples | 0]); /*END*/
      const trill = flags & 1 && row[0] < 2 ? length * 3 >> 1 : 1;      // a trill: alternate with the note above, three notes per two sixteenths
      let sounds = 0, from = hz;
      if (row[0] > 1) {                                                 // a singer: which syllable?
        const word = lyrics[(syllable - 1) % lyrics.length] || 'a', vowel = word.slice(-1);
        sounds = [sung[v] || vowel, flags & 2 && word[1] ? word[0] : 0, vowel];
        sung[v] = vowel;
        from = flags & 2 || !last[v] ? hz * .95 : last[v];              // a new syllable is approached from just below, within a syllable she slides
      }
      last[v] = hz;
      for (let k = 0; k < trill; k++) {
        const f = hz * 2 ** ((trill > 1 && k < trill - 2 && ~k & 1 ? step : 0) / 12), b = begin + k * samples / trill | 0;
        row[0] ? sustain(row, b - (sounds[1] ? 3000 : 0), samples / trill * (short ? .5 : .96) + (sounds[1] ? 3000 : 0), f, from, touch * amp, pan, sounds)   // (a consonant comes before the beat)
          : pluck(row, b, samples / trill * (short ? .5 : 1), f, touch, amp, pan);
      }
    });
  };

  const render = (L, R) => {
    // 1. play every note that starts before the end of this buffer (a note may ring on into later buffers)
    for (; !end && pos < i + CHUNK; pos += stride = S * 15 / TEMPO * slow) perform(tick++);
    // 2. this stretch of the mix is now complete: add the hall and hand it over
    for (let k = 0; k < CHUNK; k++, i++) {
      const w = i & WRAP;
      let dryL = mixL[w], dryR = mixR[w], sum = 0, wetL = 0, wetR = 0;
      mixL[w] = mixR[w] = 0;
      for (let j = 0; j < 8; j++) sum += tap[j] = line[j][i % HALL[j]];
      for (let j = 0; j < 8; j++) {
        damp[j] += .35 * (tap[j] - sum / 4 - damp[j]);                  // Householder feedback + damping of the highs
        line[j][i % HALL[j]] = damp[j] * .9 + (j & 1 ? dryR : dryL) * .5;
        j & 1 ? wetR += tap[j] : wetL += tap[j];
      }
      /*DEBUG*/ if (globalThis.QRS_DRY) wetL = wetR = 0; /*END*/
      dryL += wetL * .16; dryR += wetR * .16;
      dcL += (dryL - dcL) * .002; dcR += (dryR - dcR) * .002;           // remove any offset
      L[k] = tanh(dryL - dcL); R[k] = tanh(dryR - dcR);
    }
  };

  // ----------------------------------------------------------------------------- render-ahead player
  const pump = () => {
    if (ctx != audio) return;                                           // stopped meanwhile
    const buffer = ctx.createBuffer(2, CHUNK, S), source = ctx.createBufferSource();
    render(buffer.getChannelData(0), buffer.getChannelData(1));
    source.buffer = buffer;
    source.connect(ctx.destination);
    source.start(when = when || ctx.currentTime + .1);
    when += CHUNK / S;
    !end || i < end ? setTimeout(pump) : source.onended = () => ctx == audio && onclick();   // the end: back to PLAY
  };
  pump();
};
