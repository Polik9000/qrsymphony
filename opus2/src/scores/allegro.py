# Allegro in G major for fortepiano, strings and flute  -  a compact sonata movement (73 bars, about 2 1/4 minutes)
#
#   EXPOSITION
#     1- 8   first theme, fortepiano alone: a falling triad in long notes, a rising scale (half cadence in bar 4,
#            full cadence with trill in bar 8)
#     9-14   transition, full orchestra: the theme's head, forte; the scale now climbs through C sharp into D major;
#            three hammer strokes on its dominant and a rest (the "medial caesura")
#    15-22   second theme in D major, singing: fortepiano over held strings and pizzicato bass, then flute and violins
#            over broken chords, closing with a trill
#    23-28   closing group: running scales, cadence with a long trill, fanfare on the D major chord
#   DEVELOPMENT
#    29-32   the first theme turns to D minor, low in the violins
#    33-37   its head wanders: cellos in A minor, answered above; one step lower in G major (a "Fonte" sequence)
#    38-42   long dominant pedal, the scale idea rising through the orchestra, crescendo; a held seventh chord
#   RECAPITULATION
#    43-50   first theme, now ornamented, with soft strings and a new flute line above it
#    51-52   two bars of transition that stay at home
#    53-60   second theme in G major
#    61-66   closing group in G major
#   CODA
#    67-70   the theme's head over a tonic pedal, glancing at C major
#    71-73   rising G major arpeggio; closing chords tonic - dominant - tonic, the last one held
#
# Parts: 0 = figured bass, 1 = melody, 2 = a second line (cellos in the development, flute in the recapitulation).
TITLE = "Allegro in G"
TEMPO = 132
KEY = "G"

P_BASS = "g1 | d1/7 | g1 | c2/6 d2 | g,1 | d1/7 | g4 c4 d4/64 d4/7 | g,1 |"

PARTS = [
    # ------------------------------------------------------------------ 0: figured bass
    P_BASS +
    " g4 g g g | KD e4/43 e e e | d4 d d d | g2 KA g#2/65 | KD a4 a a a | a4 a, a, r4 |"
    " d2 c#2/65 | d1 | g2 f#2/6 | a2/64 a,4 r4 | d2 c#2/65 | d1 | g2 a4/64 a4/7 | d1 |"
    " d4 d d d | g4 g a4/7 a | d4 d d d | a2/64 a2/7 | d4 d d d | d,2 r2 |"
    " Kd d1 | a,1/7 | d1 | Ka g#1/65 | a1 | a1 | KG f#1/65 | g1 | g4 g g g |"
    " d4/7 d d d | d4/64 d d d | d4/7 d d d | d4/7 d d d | d1/7 | "
    + P_BASS +
    " b,2/6 c2/65 | d4 d d r4 |"
    " g2 f#2/65 | g1 | c2 b,2/6 | d2/64 d,4 r4 | g2 f#2/65 | g1 | c2 d4/64 d4/7 | g1 |"
    " g4 g g g | c4 c d4/7 d | g4 g g g | d2/64 d2/7 | g4 g g g | g,2 r2 |"
    " g1 | KC g1/7 | KG g1/64 | d1/7 | g4 g g g | g4 r4 d4 r4 | g,2. r4 |",

    # ------------------------------------------------------------------ 1: melody
    "d''2 b'4 g'4 | a'4 b'8 c'' d'' e'' f#''4 | g''4. f#''16 e'' d''4 b'4 | c''4 e''8 c'' b'4 a'4 |"
    " d''2 b'4 g'4 | a'4 b'8 c'' d'' e'' f#''4 | g''4 e''8 c'' b'4 a'4t | g'2 r2 |"
    " d''2 b'4 g'4 | a'4 c#''8 d'' e'' f#'' g''4 | f#''4. e''16 d'' a'4 f#'4 | b'4 g'4 e''4 d''4 |"
    " c#''8 e'' a'' e'' c#'' e'' a' c#'' | a'4 a'4 a'4 r4 |"
    " a''4. g''8 f#''4 e''4 | e''4. d''16 c#'' d''4 r4 | b''4. a''8 g''4 f#''4 | f#''4. e''8 e''4 r4 |"
    " a''4. g''8 f#''4 e''4 | e''4. d''16 c#'' d''4 r4 | b''4. a''8 f#''4 e''4t | d''2 r2 |"
    " d''16 e'' f#'' g'' a'' g'' f#'' e'' d'' e'' f#'' g'' a'' b'' c#''' d''' | b''4 g''4 e''4 c#''4 |"
    " d''16 e'' f#'' g'' a'' g'' f#'' e'' d'' e'' f#'' g'' a'' b'' c#''' d''' | f#''2 e''2t | d''4 f#''4 a''4 f#''4 | d''2 r2 |"
    " a'2 f'4 d'4 | e'4 f'8 g' a' b' c#''4 | d''4. c''16 bb' a'4 f'4 | e'4 g#'4 b'4 d''4 |"
    " c''2 r2 | e''2 c''4 a'4 | d'4 f#'4 a'4 c''4 | b'2 r2 | d''2 b'4 g'4 |"
    " a'4 b'8 c'' d'' e'' f#''4 | g''4. f#''16 e'' d''4 b'4 | c''4 d''8 e'' f#'' g'' a''4 | c'''4 a''8 f#'' d''4 c''4 | c''2 a'4 f#'4 |"
    " d''4. e''16 d'' b'4 g'4 | a'4 b'8 c'' d'' e'' f#''4 | g''4. f#''16 e'' d''4 b'4 | c''4 e''8 c'' b'4 a'4 |"
    " d''4. e''16 d'' b'4 g'4 | a'4 b'8 c'' d'' e'' f#''4 | g''4 e''8 c'' b'4 a'4t | g'2 r2 |"
    " g''8 f#'' e'' d'' c'' b' a' g' | d''4 d''4 d''4 r4 |"
    " d''4. c''8 b'4 a'4 | a'4. g'16 f#' g'4 r4 | e''4. d''8 c''4 b'4 | b'4. a'8 a'4 r4 |"
    " d''4. c''8 b'4 a'4 | a'4. g'16 f#' g'4 r4 | e''4. d''8 b'4 a'4t | g'2 r2 |"
    " g'16 a' b' c'' d'' c'' b' a' g' a' b' c'' d'' e'' f#'' g'' | e''4 c''4 a'4 f#'4 |"
    " g'16 a' b' c'' d'' c'' b' a' g' a' b' c'' d'' e'' f#'' g'' | b'2 a'2t | g'4 b'4 d''4 b'4 | g'2 r2 |"
    " d''2 b'4 g'4 | f''2 d''4 b'4 | e''2 c''4 e''4 | d''4 c''8 b' a'4 f#'4 | g'4 b'4 d''4 g''4 | g''4 r4 d''4 r4 | g'2. r4 |",

    # ------------------------------------------------------------------ 2: second line
    "r1 | r1 | r1 | r1 | r1 | r1 | r1 | r1 | r1 | r1 | r1 | r1 | r1 | r1 | r1 | r1 |"
    " r1 | r1 | r1 | r1 | r1 | r1 | r1 | r1 | r1 | r1 | r1 | r1 | r1 | r1 | r1 | r1 |"
    " e'2 c'4 a4 | a2 r2 | r1 | d'2 b4 g4 | g2 r2 | r1 | r1 | r1 | r1 | r1 |"
    " b''2 d'''2 | c'''4 b''4 a''2 | b''2. d'''4 | a''2 f#''2 | b''2 d'''2 | c'''4 b''4 a''2 | b''4 c'''4 g''4 f#''4 | g''2 r2 |",
]

VOICES = [
    # name, instrument, role, rhythm, register, level, seat
    ("fpM", "fortepiano", 1, 0, 3, 9, 5),      # melody
    ("fpA", "fortepiano", 4, 3, 3, 6, 4),      # broken chords in eighths
    ("fpS", "fortepiano", 4, 4, 3, 5, 4),      # broken chords in sixteenths
    ("vnM", "strings", 1, 0, 3, 7, 3),         # first violins: melody
    ("vnL", "strings", 1, 0, 2, 6, 3),         # the melody an octave lower
    ("flM", "flute", 1, 0, 4, 6, 8),           # flute an octave above
    ("flU", "flute", 1, 0, 3, 7, 8),           # flute at pitch
    ("v2I", "strings", 5, 3, 5, 5, 4),         # second violins: inner voice in eighths
    ("vaJ", "strings", 6, 3, 5, 5, 6),         # violas: inner voice in eighths
    ("v2S", "strings", 5, 0, 5, 4, 4),         # ... held
    ("vaS", "strings", 6, 0, 5, 4, 6),
    ("vcB", "strings", 0, 0, 3, 7, 7),         # cellos: bass
    ("cbB", "strings", 0, 0, 2, 5, 7),         # double basses
    ("pzB", "pizzicato", 0, 0, 3, 5, 7),       # plucked bass
    ("vcX", "strings", 2, 0, 3, 8, 6),         # cellos: second line
    ("flX", "flute", 2, 0, 3, 6, 8),           # flute: second line
]

TUTTI = "vnM flM v2I vaJ vcB cbB"
SECTIONS = [
    # bars, voices, dynamics start, end, ritardando
    (4, "fpM fpA", 4, 5, 0),                               # 1  first theme
    (4, "fpM fpA", 5, 6, 1),
    (3, TUTTI, 8, 8, 0),                                   # 9  transition
    (3, TUTTI, 8, 9, 1),
    (4, "fpM v2S vaS pzB", 4, 4, 0),                       # 15 second theme
    (4, "flU vnL fpA pzB", 5, 6, 1),
    (3, "fpM vnM flU v2I vaJ vcB cbB", 7, 8, 0),           # 23 closing group
    (3, "fpM vnM flU v2I vaJ vcB cbB", 8, 9, 2),
    (4, "vnM v2S vaS vcB", 3, 6, 0),                       # 29 development
    (4, "vnM vcX v2S vaS cbB fpA", 5, 6, 0),
    (1, TUTTI, 7, 7, 0),
    (4, "vnM flM fpS v2I vaJ vcB cbB", 5, 9, 0),           # 38 dominant pedal
    (1, "vnM v2S vaS vcB", 7, 4, 5),
    (4, "fpM fpA v2S vaS flX", 4, 5, 0),                   # 43 recapitulation
    (4, "fpM fpA v2S vaS pzB flX", 5, 6, 1),
    (2, TUTTI, 8, 9, 1),
    (4, "fpM v2S vaS pzB", 4, 4, 0),                       # 53 second theme
    (4, "flM vnM fpA pzB", 5, 6, 1),
    (3, "fpM vnM flU v2I vaJ vcB cbB", 7, 8, 0),           # 61 closing group
    (3, "fpM vnM flU v2I vaJ vcB cbB", 8, 9, 2),
    (4, "fpM v2S vaS vcB", 4, 3, 0),                       # 67 coda
    (2, "fpM " + TUTTI, 8, 9, 4),
    (1, "fpM vnM flM v2S vaS vcB cbB", 9, 9, 3),
]
