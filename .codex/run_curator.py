#!/usr/bin/env python3
"""Protected launcher for the deterministic curator boundary."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "community_curator.py"
INTEGRITY = Path(__file__).with_name("community-curator.sha256")


def main() -> int:
    expected = INTEGRITY.read_text(encoding="ascii").strip()
    actual = hashlib.sha256(SCRIPT.read_bytes()).hexdigest()
    if not expected or actual != expected:
        print(
            "ERROR: curator implementation failed its protected integrity check",
            file=sys.stderr,
        )
        return 1
    os.execv(sys.executable, [sys.executable, str(SCRIPT), *sys.argv[1:]])
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
