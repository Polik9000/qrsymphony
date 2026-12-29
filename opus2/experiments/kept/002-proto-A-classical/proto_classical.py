# Prototype A - classical instrumental: the opening of an Allegro in G major for fortepiano, strings and flute.
#   bars  1- 8  theme on the fortepiano alone (period: half cadence in bar 4, full cadence with trill in bar 8)
#   bars  9-16  the orchestra restates it: violins and flute carry the tune, inner strings in eighths, cellos and basses
#   bars 17-18  rising sequence (G7 -> C, A7 -> D): the flute leads, the violins answer with a figure of their own
#   bars 19-22  descending scale over the cadence approach, cadential six-four, a whole-bar trill, two closing chords
TITLE = "Allegro in G"
TEMPO = 132
KEY = "G"

PARTS = [
    # 0: figured bass
    "g1 | d1/7 | g1 | c2/6 d2 | g,1 | d1/7 | g4 c4 d4/64 d4/7 | g,2 r2 |"
    " g1 | d1/7 | g1 | c2/6 d2 | g,1 | d1/7 | g4 c4 d4/64 d4/7 | g,2 r2 |"
    " KC b2/65 c'2 | KD c#'2/65 d'2 | KG b2/6 c'2/65 | d'1/64 | d1/7 | g4 r4 g,4 r4 |",
    # 1: melody
    "d''2 b'4 g'4 | a'4 b'8 c'' d'' e'' f#''4 | g''4. f#''16 e'' d''4 b'4 | c''4 e''8 c'' a'2 |"
    " d''2 b'4 g'4 | a'4 b'8 c'' d'' e'' f#''4 | g''4 e''8 c'' b'4 a'4t | g'2 r2 |"
    " d''4. e''16 d'' b'4 g'4 | a'4 b'8 c'' d'' e'' f#''4 | g''4. f#''16 e'' d''4 b'4 | c''4 e''8 c'' a'2 |"
    " d''4. e''16 d'' b'4 g'4 | a'4 b'8 c'' d'' e'' f#''4 | g''4 e''8 c'' b'4 a'4t | g'2 r2 |"
    " d''8 g' d'' g' c'' d'' e'' c'' | e''8 a' e'' a' d'' e'' f#'' d'' |"
    " g''8 f#'' e'' d'' c'' b' a' g' | g''8 d'' b' d'' g'' d'' b' g' | a'1t | g'4 r4 g'4 r4 |",
    # 2: second line (flute) in the sequence
    "r1 | r1 | r1 | r1 | r1 | r1 | r1 | r1 | r1 | r1 | r1 | r1 | r1 | r1 | r1 | r1 |"
    " g''4 f'' e''2 | a''4 g'' f#''2 | r1 | r1 | r1 | r1 |",
]

VOICES = [
    # name, instrument, role, pattern, register, level, seat
    ("fpM", "fortepiano", 1, 0, 3, 10, 5),
    ("fpA", "fortepiano", 4, 4, 3, 6, 4),
    ("vnM", "strings", 1, 0, 3, 10, 3),
    ("flM", "flute", 1, 0, 4, 7, 6),
    ("v2I", "strings", 5, 4, 5, 5, 4),
    ("vaJ", "strings", 6, 4, 5, 5, 6),
    ("vcB", "strings", 0, 0, 3, 8, 7),
    ("cbB", "strings", 0, 0, 2, 6, 7),
    ("flX", "flute", 2, 0, 3, 9, 6),
    ("v2S", "strings", 5, 0, 5, 5, 4),
    ("vaS", "strings", 6, 0, 5, 5, 6),
]

SECTIONS = [
    # bars, voices, dynamics start, end, ritardando
    (4, "fpM fpA", 5, 6, 0),
    (4, "fpM fpA", 5, 6, 1),
    (4, "vnM flM v2I vaJ vcB cbB", 8, 8, 0),
    (4, "vnM flM v2I vaJ vcB cbB", 8, 8, 1),
    (2, "vnM flX v2S vaS vcB", 5, 7, 0),
    (2, "vnM flM v2I vaJ vcB cbB", 7, 9, 0),
    (2, "vnM flM v2I vaJ vcB cbB", 9, 9, 5),
]
