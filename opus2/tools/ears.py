"""A second opinion on "what does this sound like" from a model that has never seen this project.

    python tools/ears.py a.wav [b.wav ...] [--start s] [--end s] [--json out.json] [--top 12]

Uses the Audio Spectrogram Transformer trained on AudioSet (527 everyday-sound and music labels, multi-label).
It is NOT listening and it does not rate beauty; it answers: which labels would a classifier trained on two million
YouTube clips attach to this audio?  Used here to check that the fortepiano is heard as a keyboard instrument rather
than a synthesizer, that the voice is heard as singing rather than as an oscillator, and so on.

The score per label is the mean sigmoid probability over 10-second windows (hop 5 s).
"""
from __future__ import annotations

import json
import sys
import warnings

import numpy as np
from scipy import signal
from scipy.io import wavfile

warnings.filterwarnings("ignore")
MODEL = "MIT/ast-finetuned-audioset-10-10-0.4593"

FAMILIES = {
    "singing": ["Singing", "Female singing", "Male singing", "Child singing", "Choir", "Opera", "Vocal music", "A capella", "Chant", "Humming"],
    "synthetic_singing": ["Synthetic singing"],
    "synth": ["Synthesizer", "Theremin", "Sine wave", "Electronic organ", "Sampler", "Chirp tone", "Electronic tuner"],
    "classical": ["Classical music", "Orchestra", "Opera"],
    "keyboard": ["Piano", "Harpsichord", "Keyboard (musical)", "Electric piano"],
    "plucked": ["Plucked string instrument", "Guitar", "Harp", "Mandolin", "Zither", "Pizzicato", "Acoustic guitar"],
    "strings": ["Bowed string instrument", "String section", "Violin, fiddle", "Cello", "Double bass"],
    "woodwind": ["Wind instrument, woodwind instrument", "Flute", "Clarinet", "Oboe"],
    "organ": ["Organ", "Hammond organ", "Accordion", "Harmonica", "Bagpipes"],
    "electronic": ["Electronic music", "Video game music", "Techno", "Electronica", "Electronic dance music", "House music", "Trance music", "Ambient music", "New-age music"],
}
_state = {}


def model():
    if "m" not in _state:
        import torch
        from transformers import ASTFeatureExtractor, ASTForAudioClassification
        _state["fe"] = ASTFeatureExtractor.from_pretrained(MODEL)
        _state["m"] = ASTForAudioClassification.from_pretrained(MODEL).eval()
        _state["labels"] = [_state["m"].config.id2label[i] for i in range(len(_state["m"].config.id2label))]
        torch.set_num_threads(8)
    return _state


def load16k(path: str, start: float = 0, end: float | None = None) -> np.ndarray:
    try:
        sr, x = wavfile.read(path)
        x = x.astype(np.float32) / (32768.0 if x.dtype == np.int16 else 2147483648.0 if x.dtype == np.int32 else 1.0)
    except Exception:
        import soundfile as sf                       # ogg / flac / mp3 reference recordings
        x, sr = sf.read(path, dtype="float32")
    if x.ndim > 1:
        x = x.mean(axis=1)
    x = x[int(start * sr): int(end * sr) if end else None]
    g = np.gcd(int(sr), 16000)
    return signal.resample_poly(x, 16000 // g, int(sr) // g).astype(np.float32)


def tag_array(x: np.ndarray, window: float = 10.0, hop: float = 5.0) -> np.ndarray:
    import torch
    st = model()
    n, w, h = len(x), int(window * 16000), int(hop * 16000)
    starts = list(range(0, max(1, n - w // 2), h)) if n > w else [0]
    probs = []
    with torch.no_grad():
        for s in starts:
            seg = x[s:s + w]
            if len(seg) < 16000:
                continue
            inp = st["fe"](seg, sampling_rate=16000, return_tensors="pt")
            probs.append(torch.sigmoid(st["m"](**inp).logits)[0].numpy())
    return np.mean(probs, axis=0)


def summarize(p: np.ndarray, top: int = 12) -> dict:
    labels = model()["labels"]
    order = np.argsort(p)[::-1][:top]
    fam = {}
    for name, members in FAMILIES.items():
        vals = [(float(p[labels.index(m)]), m) for m in members if m in labels]
        best = max(vals)
        fam[name] = {"score": round(best[0], 3), "label": best[1]}
    return {"top": [(labels[i], round(float(p[i]), 3)) for i in order], "families": fam,
            "music": round(float(p[labels.index("Music")]), 3), "speech": round(float(p[labels.index("Speech")]), 3)}


def tag(path: str, start: float = 0, end: float | None = None, top: int = 12) -> dict:
    return summarize(tag_array(load16k(path, start, end)), top)


if __name__ == "__main__":
    argv = sys.argv[1:]
    def opt(name, default=None, cast=float):
        if name in argv:
            i = argv.index(name); v = cast(argv[i + 1]); del argv[i:i + 2]; return v
        return default
    start, end, top = opt("--start", 0.0), opt("--end", None), opt("--top", 12, int)
    out = opt("--json", None, str)
    res = {}
    for path in argv:
        r = res[path] = tag(path, start, end, top)
        print(f"\n{path}  [{start}-{end or 'end'} s]   Music {r['music']}  Speech {r['speech']}")
        print("  top:", ", ".join(f"{l} {s}" for l, s in r["top"]))
        print("  families:", ", ".join(f"{k} {v['score']} ({v['label']})" for k, v in r["families"].items()))
    if out:
        open(out, "w", encoding="utf-8").write(json.dumps(res, indent=1))
