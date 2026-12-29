# Prototype B - vocal: "Jubilate, alleluia" for four-part choir and strings, Andante, D major.
#   bars  1- 2  the strings alone state the opening
#   bars  3- 6  "Jubilate, jubilate" (choir alone)  -  I-IV-I, then up through vii6 and I6 to a half cadence
#   bars  7-10  "Alleluia, alleluia"  -  the soprano descends d''-c''-b'-b flat-a'-g'-f sharp' over V65/IV, IV, ii, a borrowed
#               diminished ii6 (the B flat), the cadential six-four and V7
#   bars 11-12  "Amen"  -  minor plagal close over a tonic pedal
# Parts: 0 = bass (figured), 1 = soprano, 2 = alto, 3 = tenor.  A star marks the start of a syllable.
TITLE = "Jubilate"
TEMPO = 66
KEY = "D"

PARTS = [
    # 0: bass
    "d4 d4 g,2 | d1 | d4* d4* g,2* | d1* | g4* e4*/6 f#2*/6 | g2* a2 |"
    " f#4*/6 KG f#4*/65 KD g2* | e2* Kd g,2/6 | KD a,4*/64 a,4*/64 a,2*/7 | d1* | Kd d1*/64 | KD d1* |",
    # 1: soprano
    "a'4 a'4 b'2 | a'1 | a'4* a'4* b'2* | a'1* | b'4* c#''4* d''2* | d''2* c#''2 |"
    " d''4* c''4* b'2* | b'2* bb'2 | a'4* a'4* g'2* | f#'1* | g'1* | f#'1* |",
    # 2: alto
    "f#'4 f#'4 g'2 | f#'1 | f#'4* f#'4* g'2* | f#'1* | g'4* g'4* a'2* | g'2* e'2 |"
    " d'4* d'4* d'2* | e'1* | d'4* d'4* c#'2* | d'1* | bb1* | a1* |",
    # 3: tenor
    "d'4 d'4 d'2 | d'1 | d'4* d'4* d'2* | d'1* | d'4* e'4* d'2* | b2* a2 |"
    " a4* a4* g2* | g1* | f#4* f#4* e2* | d1* | d1* | d1* |",
]

VOICES = [
    # name, instrument, role, pattern, register, level, seat
    ("chS", "choir", 1, 0, 3, 10, 3),
    ("chA", "choir", 2, 0, 3, 8, 4),
    ("chT", "choir", 3, 0, 3, 8, 6),
    ("chB", "choir", 0, 0, 3, 9, 7),
    ("stS", "strings", 1, 0, 3, 3, 3),
    ("stA", "strings", 2, 0, 3, 3, 4),
    ("stT", "strings", 3, 0, 3, 3, 6),
    ("stB", "strings", 0, 0, 3, 3, 7),
    ("cbB", "strings", 0, 0, 2, 3, 7),
]

SECTIONS = [
    # bars, voices, dynamics start, end, ritardando
    (2, "stS stA stT stB cbB", 8, 8, 0),
    (4, "chS chA chT chB", 5, 7, 0),
    (2, "chS chA chT chB stS stA stT stB cbB", 7, 6, 0),
    (2, "chS chA chT chB stS stA stT stB cbB", 5, 4, 2),
    (2, "chS chA chT chB stS stA stT stB cbB", 3, 2, 6),
]

LYRICS = "ju bi la te ju bi la te a le lu ja a le lu ja a me"
