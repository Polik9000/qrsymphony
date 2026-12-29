/* Prototype C — "Integer Chorale": classic bytebeat (control baseline)
   The whole piece is one integer expression of the sample counter t at 8 kHz, 8-bit output —
   exactly the 2011 "one-liner" idiom: saw melodies made by multiplying t, note tables indexed by bit-shifts of t,
   envelopes from inverted counters, rhythm from AND/shift masks. No filters, no state.
   A minor pentatonic; multipliers k give 3.906*k Hz (56 = A3, 67 = C4, 75 = D4, 84 = E4, 100 = G4, 112 = A4). */
const S = 48000, CHUNK = 96000, CHUNKS = 21;                    // 42 s
let audio = 0;
const show = label => document.body.innerHTML =
  '<button style="position:fixed;inset:0;width:100%;border:0;background:#0b0b14;color:#fff;font:9vw sans-serif">' + label;
show('▶ PLAY');

// the formula: t counts 8 kHz samples; returns 0..255
const beat = t => {
  const bar = t >> 15;                                          // 4.096 s per bar, 8 steps of 4096 samples
  const lead = [112, 100, 84, 100, 112, 134, 150, 134, 112, 100, 84, 75, 84, 100, 84, 67][t >> 12 & 15];
  const bass = [28, 28, 21, 25][t >> 15 & 3];
  const env = 255 - (t >> 4 & 255);                             // decay inside each step
  return ((t * lead >> 3 & 127) * env >> 8)                     // saw melody, plucked
       + ((t * lead >> 2 & 63) * (bar > 3) * env >> 9)          // octave double enters at bar 4
       + (t * bass >> 4 & 64)                                   // square bass
       + ((t * (t >> 9 & 3 ^ 2) >> 2 & 31) * (bar > 1))         // XOR-patterned inner voice
       + (((t >> 2) * (t >> 5) & 32) * !(t >> 10 & 3) * (bar > 1));   // noise tick on the beat
};

onclick = () => {
  if (audio) { audio.close(); audio = 0; show('▶ PLAY'); return; }
  const ctx = audio = new AudioContext({ sampleRate: S });
  show('■ STOP');
  let i = 0, n = 0, when = 0;
  const pumpAudio = () => {
    if (ctx != audio) return;
    const buffer = ctx.createBuffer(2, CHUNK, S), source = ctx.createBufferSource();
    const L = buffer.getChannelData(0), R = buffer.getChannelData(1);
    for (let k = 0; k < CHUNK; k++, i++) {                      // 8 kHz sample-and-hold, as bytebeat players do
      const v = ((beat(i / 6 | 0) & 255) - 128) / 160 * Math.min(1, (CHUNKS * CHUNK - i) / CHUNK);
      L[k] = R[k] = v;
    }
    source.buffer = buffer; source.connect(ctx.destination);
    source.start(when = when || ctx.currentTime + .1); when += CHUNK / S;
    ++n < CHUNKS ? setTimeout(pumpAudio) : source.onended = () => ctx == audio && onclick();
  };
  pumpAudio();
};
