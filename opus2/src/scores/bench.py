# Instrument test bench (not music): every instrument plays the same scale, then the continuo textures and the choir.
TITLE = "Bench"
TEMPO = 120
KEY = "C"

PARTS = [
    # 0: figured bass
    "c1 | c1 | c1 | c1 | c1 | c1 | c1 | c1 | c2 e2/6 | f2 g2/7 | c2 f2 | g2/7 c2 |",
    # 1: melody
    "c'4 d' e' f' | g' a' b' c'' | c'4 d' e' f' | g' a' b' c'' | c'4 d' e' f' | g' a' b' c'' |"
    " c'4* d'* e'* f'* | g'* a' b' c''* | g'1 | a'2 g'2 | e'2* f'2* | d'2* c'2* |",
]

VOICES = [
    # name, instrument, role, pattern, register, level, seat
    ("fpM", "fortepiano", 1, 0, 3, 10, 5),
    ("stM", "strings", 1, 0, 3, 10, 3),
    ("flM", "flute", 1, 0, 4, 10, 6),
    ("soM", "soprano", 1, 0, 3, 10, 5),
    ("fpA", "fortepiano", 4, 5, 3, 8, 5),
    ("stI", "strings", 5, 4, 5, 6, 4),
    ("stJ", "strings", 6, 4, 5, 6, 6),
    ("pzB", "pizzicato", 8, 3, 2, 10, 7),
    ("chA", "choir", 5, 8, 4, 8, 3),
    ("chT", "choir", 6, 8, 4, 8, 6),
    ("chB", "choir", 0, 0, 3, 8, 7),
]

SECTIONS = [
    # bars, voices, dynamics start, end, ritardando
    (2, "fpM", 6, 6, 0),
    (2, "stM", 6, 6, 0),
    (2, "flM", 6, 6, 0),
    (2, "soM", 6, 6, 0),
    (2, "stM fpA stI stJ pzB", 6, 6, 0),
    (2, "soM chA chT chB", 6, 6, 2),
]

LYRICS = "a le lu ja"
