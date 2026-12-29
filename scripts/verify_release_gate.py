#!/usr/bin/env python3
"""Unified Python release gate: tests + manifest/leak guards (stdlib only)."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def run(cmd: list[str], cwd: Path) -> int:
    print(f"$ {' '.join(cmd)}")
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["LC_ALL"] = "C"
    return subprocess.call(cmd, cwd=str(cwd), env=env)


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    steps = [
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py"],
        [sys.executable, "-m", "unittest", "discover", "-s", "wildcards/tests", "-p", "test_*.py"],
        ["bash", str(root / "scripts" / "verify_manifest_gate.sh")],
        ["bash", str(root / "scripts" / "verify_manifest_and_leaks.sh")],
        [sys.executable, str(root / "scripts" / "verify_manifest.py"), str(root)],
    ]
    for cmd in steps:
        rc = run(cmd, root)
        if rc != 0:
            print(f"GATE FAILED (exit {rc})", file=sys.stderr)
            return rc
    print("RELEASE GATE PASSED (exit 0)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
