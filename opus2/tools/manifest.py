"""Prove that the first project is left untouched.

    python tools/manifest.py take     # SHA-256 of every file of project 1 -> experiments/previous-project.sha256.json
    python tools/manifest.py check    # compare the tree with that snapshot; exit code 1 on any difference

Covered: everything in the repository root except opus2/, .venv/, node_modules/ and Python byte-code caches.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

OPUS = Path(__file__).resolve().parent.parent
REPO = OPUS.parent
SNAP = OPUS / "experiments" / "previous-project.sha256.json"
SKIP = {"opus2", ".venv", "node_modules", "__pycache__", ".git", ".claude"}


def scan() -> dict[str, str]:
    out = {}
    for p in sorted(REPO.rglob("*")):
        rel = p.relative_to(REPO)
        if any(part in SKIP for part in rel.parts) or not p.is_file():
            continue
        out[rel.as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    now = scan()
    if cmd == "take":
        if SNAP.exists():
            print("snapshot already exists - not overwritten:", SNAP)
            return 1
        SNAP.write_text(json.dumps(now, indent=0), encoding="utf-8")
        print(f"snapshot of {len(now)} files written")
        return 0
    old = json.loads(SNAP.read_text(encoding="utf-8"))
    changed = sorted(k for k in old if k in now and old[k] != now[k])
    missing = sorted(k for k in old if k not in now)
    added = sorted(k for k in now if k not in old)
    res = {"files_in_snapshot": len(old), "files_now": len(now), "changed": changed, "missing": missing, "added": added,
           "identical": not (changed or missing or added)}
    print(json.dumps(res, indent=1))
    (OPUS / "experiments" / "verification").mkdir(parents=True, exist_ok=True)
    (OPUS / "experiments" / "verification" / "previous-project-check.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    return 0 if res["identical"] else 1


if __name__ == "__main__":
    sys.exit(main())
