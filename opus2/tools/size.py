"""How big is a candidate in the only unit that counts - bytes of DEFLATE behind the bootstrap?

    python tools/size.py build/<name>.js [--exact]

Minifies like the real build, deflates with zopfli (15 iterations; --exact = 1000 as in the release) and prints
the size against the budget of one version-40 QR code at level L.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import qrsym  # noqa: E402


def measure(js: Path, iterations: int = 15) -> dict:
    tmp = ROOT / "experiments" / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    out = tmp / f"size-{js.stem}.min.js"
    subprocess.run(["node", str(ROOT / "tools" / "build.mjs"), str(js), "--out", str(out)], check=True, capture_output=True, cwd=ROOT)
    code = out.read_text(encoding="utf-8")
    raw = qrsym.best_deflate(code.encode("utf-8"), iterations)
    budget = qrsym.max_payload_bytes("loop", "L")
    return {"minified": len(code.encode("utf-8")), "deflate": len(raw), "budget": budget, "spare": budget - len(raw),
            "pct": round(100 * len(raw) / budget, 1)}


if __name__ == "__main__":
    js = Path(sys.argv[1])
    js = js if js.is_absolute() else Path.cwd() / js
    print(json.dumps(measure(js, 1000 if "--exact" in sys.argv else 15)))
