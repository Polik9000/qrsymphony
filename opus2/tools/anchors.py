"""Reference anchors: what do the two judging models say about REAL recordings of this kind of music?

    python tools/anchors.py            # download (once), score, write experiments/reference/anchors.json

The recordings come from Wikimedia Commons (public-domain or free-licence performances).  They are used only as a
measuring scale for tools/ears.py (audio tagger) and tools/aesthetics.py (quality predictor); nothing of them is
shipped, and they are not part of the deliverables.  Sources are listed in experiments/reference/SOURCES.md.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

import numpy as np
from scipy.io import wavfile

ROOT = Path(__file__).resolve().parent.parent
REF = ROOT / "experiments" / "reference"
sys.path.insert(0, str(ROOT / "tools"))
UA = "qr-music-research/0.1"

ANCHORS = [
    # key, Commons file title, excerpt start, excerpt end (s), what it is
    ("piano", "File:Mozart - Piano Sonata No. 16 in C major - I. Allegro.ogg", 0, 40, "solo piano, Mozart sonata K.545, Allegro"),
    ("strings", "File:Mozart - Eine kleine Nachtmusik - 1. Allegro.ogg", 0, 40, "string orchestra, Mozart K.525, Allegro"),
    ("quartet", "File:Mozart - String Quartet No. 15 in D minor, K421 - I. Allegro moderato (Musopen String Quartet).flac", 0, 40, "string quartet, Mozart K.421"),
    ("flute", "File:Wolfgang Amadeus Mozart - flute concerto in g major, k. 313 - i. allegro maestoso.ogg", 60, 100, "flute and orchestra, Mozart K.313"),
    ("soprano", "File:Mozart - Vesperae Solemmes de Confessore - Laudate Dominum.ogg", 40, 80, "soprano solo with orchestra, Mozart K.339 Laudate Dominum"),
    ("choir", "File:Ave verum Mozart Senftenberg2008.ogg", 10, 50, "mixed choir with accompaniment, Mozart Ave verum corpus"),
]


def curl_json(params: dict) -> dict:
    cmd = ["curl", "-s", "--max-time", "60", "-A", UA, "-G", "https://commons.wikimedia.org/w/api.php"]
    for k, v in params.items():
        cmd += ["--data-urlencode", f"{k}={v}"]
    return json.loads(subprocess.run(cmd, capture_output=True, check=True).stdout.decode("utf-8"))


def fetch(key: str, title: str) -> tuple[Path, dict]:
    REF.mkdir(parents=True, exist_ok=True)
    meta_file = REF / f"{key}.meta.json"
    ext = title.rsplit(".", 1)[1]
    dest = REF / f"{key}.{ext}"
    if dest.exists() and meta_file.exists():
        return dest, json.loads(meta_file.read_text(encoding="utf-8"))
    # Special:FilePath redirects to the file itself (no API call needed); the licence is looked up separately, politely
    name = title.split(":", 1)[1].replace(" ", "_")
    url = "https://commons.wikimedia.org/wiki/Special:FilePath/" + urllib.parse.quote(name)
    meta = {"title": title, "url": url, "page": "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_")), "licence": None}
    try:
        d = curl_json({"action": "query", "titles": title, "prop": "imageinfo", "iiprop": "extmetadata", "format": "json"})
        em = next(iter(d["query"]["pages"].values()))["imageinfo"][0].get("extmetadata", {})
        meta["licence"] = em.get("LicenseShortName", {}).get("value")
    except Exception:
        pass
    time.sleep(3)
    subprocess.run(["curl", "-s", "-L", "--max-time", "600", "-A", UA, "-o", str(dest), url], check=True)
    if dest.stat().st_size < 100000:
        head = dest.read_bytes()[:120]
        dest.unlink()
        raise RuntimeError(f"download failed: {head!r}")
    meta_file.write_text(json.dumps(meta, indent=1), encoding="utf-8")
    time.sleep(2)
    return dest, meta


def excerpt(src: Path, key: str, start: float, end: float) -> Path:
    import soundfile as sf
    out = REF / f"{key}.excerpt.wav"
    if out.exists():
        return out
    x, sr = sf.read(str(src), dtype="float32", always_2d=True)
    seg = x[int(start * sr): int(end * sr)]
    if seg.shape[1] == 1:
        seg = np.repeat(seg, 2, axis=1)
    wavfile.write(out, sr, (np.clip(seg[:, :2], -1, 1) * 32767).astype(np.int16))
    return out


def main():
    import aesthetics
    import ears
    rows, sources = {}, ["# Reference recordings (measuring scale only - not shipped)\n"]
    wavs = {}
    for key, title, a, b, what in ANCHORS:
        try:
            src, meta = fetch(key, title)
            wavs[key] = excerpt(src, key, a, b)
            sources.append(f"- **{key}** — {what}. {meta['page']} — licence: {meta['licence']}; excerpt {a}–{b} s.")
            rows[key] = {"what": what, "source": meta["page"], "licence": meta["licence"], "excerpt_s": [a, b]}
        except Exception as e:                           # a missing anchor is reported, not fatal
            rows[key] = {"what": what, "error": f"{type(e).__name__}: {str(e)[:160]}"}
    aes = aesthetics.score([str(w) for w in wavs.values()])
    for key, w in wavs.items():
        t = ears.tag(str(w), top=10)
        rows[key].update({"aesthetics": aes[str(w)]["mean"], "top": t["top"], "families": {k: v["score"] for k, v in t["families"].items()}})
    (REF / "anchors.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    (REF / "SOURCES.md").write_text("\n".join(sources) + "\n", encoding="utf-8")
    for key, r in rows.items():
        if "error" in r:
            print(f"{key:8} ERROR {r['error']}")
            continue
        fam = ", ".join(f"{k} {v}" for k, v in r["families"].items() if v >= 0.03)
        print(f"{key:8} PQ {r['aesthetics']['PQ']} CE {r['aesthetics']['CE']} | " + ", ".join(f"{l} {s}" for l, s in r["top"][1:7]))
        print(f"{'':8} fam: {fam}")


if __name__ == "__main__":
    main()
