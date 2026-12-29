/* =====================================================================================
   QR OPUS 2  —  a fortepiano, a small orchestra and a score that fit in one QR code
   -------------------------------------------------------------------------------------
   Readable source. tools/compose.py writes the music into the SCORE block below,
   tools/build.mjs minifies the file, the result is compressed and written as one decimal
   number behind a tiny decompression bootstrap.

   Nothing is recorded or sampled. The page holds
     - a score in 18th-century shorthand: melodic lines and a FIGURED BASS (a bass line with
       numbers that name the chord above each note),
     - a continuo player that works the figures out into inner voices and broken chords,
     - instruments that turn every note into sound:
         fortepiano, pizzicato  two vibrating strings per key (Karplus-Strong delay lines)
         strings, flute         several players each: band-limited sawtooth waves with vibrato
                                and bow or breath noise through a resonant filter
     - a concert hall (eight feedback delay lines).
   ===================================================================================== */

/*SCORE*/
// Allegro in G major for fortepiano, strings and flute  -  a compact sonata movement (73 bars, about 2 1/4 minutes)
//
//   EXPOSITION
//     1- 8   first theme, fortepiano alone: a falling triad in long notes, a rising scale (half cadence in bar 4,
//            full cadence with trill in bar 8)
//     9-14   transition, full orchestra: the theme's head, forte; the scale now climbs through C sharp into D major;
//            three hammer strokes on its dominant and a rest (the "medial caesura")
//    15-22   second theme in D major, singing: fortepiano over held strings and pizzicato bass, then flute and violins
//            over broken chords, closing with a trill
//    23-28   closing group: running scales, cadence with a long trill, fanfare on the D major chord
//   DEVELOPMENT
//    29-32   the first theme turns to D minor, low in the violins
//    33-37   its head wanders: cellos in A minor, answered above; one step lower in G major (a "Fonte" sequence)
//    38-42   long dominant pedal, the scale idea rising through the orchestra, crescendo; a held seventh chord
//   RECAPITULATION
//    43-50   first theme, now ornamented, with soft strings and a new flute line above it
//    51-52   two bars of transition that stay at home
//    53-60   second theme in G major
//    61-66   closing group in G major
//   CODA
//    67-70   the theme's head over a tonic pedal, glancing at C major
//    71-73   rising G major arpeggio; closing chords tonic - dominant - tonic, the last one held
//
// Parts: 0 = figured bass, 1 = melody, 2 = a second line (cellos in the development, flute in the recapitulation).
// (written with tools/compose.py from allegro.py: PARTS[0] is the figured bass, PARTS[1] the melody)
const TITLE = "Allegro in G", TEMPO = 132, TONIC = 19, MODE = 0;
const PARTS = [
  "rdzagxNS`zhC<yAz@`q@@@@w%|>@@@?@@@Uw%{Rw$A@@@@r@@lU{QeUxQyTr@lU{QeUyAz@`@@@@C@zA@<@@@yVzR<@@@rRnw*qdzagw.{gedw#w%{be@@@@z=@@@y@@@@z@@@@z@@@@zdgzagxNS`zhC<yAz@`xT{SA@@lU{QeNxQyTr@lqU{QeNyAz@g@@@@<@zA@C@@@yOzRC@@@rRnqdw$zdw%ydzaC@@@@l=lW",
  "V>>A////AJ$$?>A0,??U>>A////AA,,?u?QnV>>w%A0///AH$$=>C>w%q>?w$-01+,0*0>@@lqI-??I$$AlqG-??I-@lL-??I$$AlqG->u?Qn%&&&&$$$$&&&&&&&>>>>&&&&&$$$$&&&&&&&rTuQ?BB>Pnw*O>>A///s/AJt$$?>w.?BBBQnT>>w#w%<BBBQnT>>A////AJ$$?>A////AB,,>?R>>qG&$>>A////AJ$$?>A0,??L&$>>A////AA,,?u?Qnq.-------D@@lI-??I$$AlqG-??I-@lL-??I$$AlqG->u?Qn%&&&&$$$$&&&&&&&>>>>&&&&&$$$$&&&&&&&rTuQ?BB>PnV>>w$qQ>>w%U>B?--?>ABBC@l=lW",
  "pppppppppw%pppw%w$ppppppppppppppppw*pppw.pP>>Rnw#w%pU>>RpppppnqqTT??Q\\BOPUT??QAA=?S"
];
const VOICES = "010395043364044354210373210263310468310378253554263556250544260546200377200257100357220386320368";
const SECTIONS = "40003450400035613052g8803052g891407i9440406du5613053d7803053d892402rs36040gzu5601052g7704052k590102rs74540qgz45040wsj5612052g891407i9440406cq5613053d7803053d892402rl4302052h894105yh993";
/*END*/

const S = 48000;                    // sample rate
const CHUNK = 65536;                // samples per rendered buffer (1.4 s)
const WRAP = 1048575;               // the mix is a ring of 2^20 samples
const { sin, min, max, tanh, PI } = Math;
const SOLO = globalThis.QRS_LAYERS ?? -1;       // analysis only: render a subset of the voices

// ------------------------------------------------------------------------------- reading the score
// A part is a string, one character per note:  value = duration index * 9 + (scale steps from the previous note + 4).
// Writing steps instead of pitches means a sequence, an imitation or a transposed reprise is the *same text*
// again, which the compression of the page then stores only once.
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
        if (!passing && (figure || p != bass[t - 1])) {             // (a repeated bass note without a new figure keeps its chord)
          harmony = 1 << p % 12; for (const step of FIGURES[figure]) harmony |= 1 << pitch(degree + +step) % 12;
        }
        for (let k = 0; k < n; k++) bass[t + k] = p, chord[t + k] = harmony;
      }
      t += n; octave = accidental = flags = figure = passing = 0;
    } else if (v < 80) t += DURATIONS[v - 72];                          // a rest
    else if (v < 82) octave += v > 80 ? -7 : 7;                         // the next note an octave higher / lower
    else if (v < 84) accidental = v > 82 ? -1 : 1;                      // sharp / flat
    else if (v < 86) flags |= v - 83;                                   // 1 = trill, 2 = staccato
    else if (v < 87) newKey = 1;
    else if (v < 93) figure = v - 86;
    else passing = 1;                                                   // passing bass note: the chord stays
  }
  return notes;
});
/*DEBUG*/ globalThis.QRS_DECODED = { parts, bass, chord }; /*END*/

// Voices: who plays what.  Six digits each: instrument, role, rhythm, register, level, seat (left-right).
//   role 0-3: plays that written part;  4: broken chords up from the bass (Alberti bass);
//   5, 6: the first / second chord note under the melody (inner voices).
//   rhythm of roles 4-6: 0 = once a bar, 1 = half notes, 2 = quarters, 3 = eighths, 4 = sixteenths (and at every change of chord)
// Sections: eight characters each: length in bars (1-9), active voices (4 base-36 digits), dynamics at start and end, closing ritardando.
const voices = VOICES.match(/.{6}/g);
const sections = SECTIONS.match(/.{8}/g);

// Instruments.  Struck or plucked strings: [hammer hardness, sustain, level]
//               Bowed or blown: [players, their spread in tuning and timing, vibrato depth, attack, release (samples),
//                                bow or breath noise, level, filter Hz, filter Hz per Hz of the note]
const INSTRUMENTS = [
  [1, 1.5, .55],                                                        // 0 fortepiano
  [.4, .22, .6],                                                        // 1 pizzicato
  [3, .004, .004, 2600, 2600, .03, .3, 600, 2],                         // 2 string section
  [1, 0, .003, 1600, 3000, .08, .4, 0, 1.5]                             // 3 flute
];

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
  let section = -1, sectionStart = 0, sectionEnd = 0, text, active, slow = 1, tune = 60;
  const mixL = new Float32Array(WRAP + 1), mixR = new Float32Array(WRAP + 1);     // every note is added in here
  const HALL = [733, 1019, 1361, 1657, 1973, 2281, 2609, 2887];           // reverb delay lines (samples)
  const line = HALL.map(n => new Float32Array(n)), damp = HALL.map(n => 0), tap = [];

  // white noise, deterministic (xorshift32) so every playback is identical
  const noise = () => (seed ^= seed << 13, seed ^= seed >>> 17, (seed ^= seed << 5) / 2 ** 31);
  // band-limited sawtooth (polyBLEP): p = phase 0..1, d = phase increment
  const saw = (p, d) => 2 * p - 1 - (p < d ? (p /= d, 2 * p - p * p - 1) : p > 1 - d ? (p = (p - 1) / d, p * p + 2 * p + 1) : 0);

  // ----------------------------------------------------------------------------- struck / plucked strings
  // Karplus-Strong: a delay line one period long, fed back through a gentle low-pass. Two strings per key, a cent apart.
  const pluck = (row, start, length, hz, amp, pan) => {
    for (let string = 2; string--;) {
      const soften = min(.5, 3.4e4 / hz / hz);                          // loop low-pass: less of it for high notes, or they die at once
      const period = S / hz * (1 + string * .0012) - soften, n = period - .1 | 0, allpass = (1 - period + n) / (1 + period - n);
      const delay = new Float32Array(n), contact = n / (2 + 5 * amp * row[0]);       // a harder hammer touches the string more briefly
      for (let k = 0; k < n; k++) delay[k] = (k < contact && sin(PI * k / contact)) - 2 * contact / PI / n + .15 * noise();
      let before = 0, apIn = 0, apOut = 0, fade = 1;
      for (let k = 0, j = 0; k < length + 15e3; k++) {
        const x = delay[j], y = (x + soften * (before - x)) * (1 - 1 / (9.7 * row[1] * hz ** .5));   // (the last factor: how long the string rings)
        before = x;
        delay[j] = apOut = allpass * (y - apOut) + apIn; apIn = y;      // all-pass: the fractional part of the period (tuning)
        if (++j == n) j = 0;
        if (k > length) fade *= .9999;                                  // key released: the damper falls
        const out = x * fade * amp * row[2], w = start + k & WRAP;
        mixL[w] += out * (1.1 - pan - string * .2); mixR[w] += out * (pan - .1 + string * .2);
      }
    }
  };

  // ----------------------------------------------------------------------------- bowed and blown notes
  const sustain = (row, start, length, hz, amp, pan) => {
    for (let u = row[0]; u--;) {                                        // every player of a section on their own:
      const rate = (5.3 + .6 * noise()) * 2 * PI / S, lag = 9 * noise(), seat = pan + (u - 1) * .2;
      const begin = max(i, start + 2e5 * row[1] * noise()) | 0, step = hz * (1 + row[1] * noise()) / S;   // not quite together, not quite in tune
                                                                        // (but never inside audio that has already been handed over)
      const cut = min(.9, (row[7] + row[8] * hz) * 1.31e-4);
      let phase = noise() ** 2, level = 0, bow = 1, low = 0, band = 0;
      for (let k = 0; k < length + 6 * row[4]; k++) {
        const wobble = min(1, k / 12e3) * sin(k * rate + lag), inc = step * (1 + row[2] * wobble);      // vibrato sets in after the note has begun
        phase = (phase + inc) % 1; bow *= .9997;
        band += cut * (saw(phase, inc) + row[5] * noise() - low - .65 * band); low += cut * band;       // the wave plus bow or breath noise, through a resonant low-pass
        level += ((k < length ? .65 + .35 * bow : 0) - level) / (k < length ? row[3] : row[4]);         // attack with a slight accent, release
        const out = low * level * (1 + .08 * wobble) * amp * row[6], w = begin + k & WRAP;
        mixL[w] += out * (1 - seat); mixR[w] += out * seat;
      }
    }
  };

  // ----------------------------------------------------------------------------- the continuo player and conductor
  // the k-th chord note above (dir 1) or below (dir -1) a pitch, in the harmony sounding at sixteenth t
  const chordNote = (t, p, k, dir) => { for (; k--;) do p += dir; while (!(chord[t] >> p % 12 & 1)); return p; };
  // does an accompaniment voice with this rhythm start a note at sixteenth t?
  const starts = (t, rhythm) => chord[t] && (t % (16 >> rhythm) == 0 || chord[t] != chord[t - 1] || bass[t] != bass[t - 1]);

  const perform = t => {
    for (; t >= sectionEnd; active = parseInt(text.slice(1, 5), 36) & SOLO) {           // next section: who plays, how loud
      if (!(text = sections[++section])) return end = pos + 3.5 * S;    // the score is over: leave time for the hall to ring out
      sectionStart = sectionEnd; sectionEnd += 16 * text[0];
    }
    const touch = (2 + +text[5] + (text[6] - text[5]) * (t - sectionStart) / (sectionEnd - sectionStart)) / 11    // dynamics: 0 = pp ... 9 = ff, gliding
      * (t % 16 ? t % 4 ? .88 : 1 : 1.12);                              // strong and weak sixteenths of the bar
    slow = 1 + text[7] * .07 * max(0, (t - sectionEnd + 9) / 8) ** 2;   // ritardando over the last half bar
    if (parts[1][t]) tune = parts[1][t][0];
    voices.map(([instrument, role, rhythm, register, level, seat], v) => {
      if (!(active >> v & 1)) return;
      let pitch, length, flags = 0, step;
      const written = parts[role] && parts[role][t];
      if (written) [pitch, length, flags, step] = written, pitch += 12 * (register - 3);
      else if (role > 3 && starts(t, rhythm)) {
        pitch = role > 4 ? chordNote(t, min(tune, 43 + 6 * register), role - 4, -1)              // inner voice under the melody
          : chordNote(t, bass[t] + 12 * (register - 3), [0, 2, 1, 2][(t >> 4 - rhythm) % 4], 1); // broken chord: low, top, middle, top
        for (length = 1; chord[t + length] && !starts(t + length, rhythm); length++);
        flags = rhythm > 1 && 2;                                        // rhythmic accompaniment is played short
      } else return;
      const row = INSTRUMENTS[instrument], samples = length * stride, amp = touch * level / 10 * (1 + .1 * noise());
      const begin = pos + 600 * noise() + 700 | 0;                      // nobody plays exactly together
      /*DEBUG*/ globalThis.QRS_NOTES && QRS_NOTES.push([v, t, length, pitch, +touch.toFixed(3), begin, flags, samples | 0]); /*END*/
      const trill = flags & 1 ? length * 3 >> 1 : 1;                    // a trill: alternate with the note above, three notes per two sixteenths
      for (let k = 0; k < trill; k++)
        (row[3] ? sustain : pluck)(row, begin + k * samples / trill | 0, samples / trill * (flags & 2 ? .5 : .97),
          440 * 2 ** ((pitch - 69 + (k < trill - 2 && ~k & 1 && step)) / 12), amp, seat / 10);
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
      L[k] = tanh(dryL + wetL * .16); R[k] = tanh(dryR + wetR * .16);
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
