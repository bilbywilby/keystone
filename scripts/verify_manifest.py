#!/usr/bin/env python3
"""Verify MANIFEST.sha256 entries deterministically (stdlib only)."""
from __future__ import annotations

import hashlib
import os
import sys
from pathlib import Path

SKIP_PARTS = {".git", "__pycache__", ".pytest_cache", "build", ".gradle"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(str(path), flags)
    with os.fdopen(fd, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def verify(root: Path) -> int:
    manifest = root / "MANIFEST.sha256"
    if not manifest.is_file() or manifest.is_symlink():
        print(f"ERROR: missing or symlink manifest: {manifest}", file=sys.stderr)
        return 2

    errors = 0
    checked = 0
    seen = set()
    prev_rel = None
    for lineno, raw in enumerate(manifest.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("  ", 1)
        if len(parts) != 2:
            print(f"ERROR: line {lineno}: malformed entry", file=sys.stderr)
            errors += 1
            continue
        expected, rel = parts
        if rel in seen:
            print(f"ERROR: duplicate manifest entry: {rel}", file=sys.stderr)
            errors += 1
        seen.add(rel)
        if prev_rel is not None and rel < prev_rel:
            print(f"ERROR: manifest not sorted at line {lineno}: {rel}", file=sys.stderr)
            errors += 1
        prev_rel = rel
        target = root / rel
        if any(p in SKIP_PARTS for p in Path(rel).parts):
            continue
        if target.is_symlink() or not target.is_file():
            print(f"ERROR: missing or symlink target: {rel}", file=sys.stderr)
            errors += 1
            continue
        actual = sha256_file(target)
        if actual != expected:
            print(f"MISMATCH: {rel} (expected {expected}, got {actual})", file=sys.stderr)
            errors += 1
        checked += 1

    if errors:
        print(f"FAIL: {errors} error(s) across {checked} checked file(s).", file=sys.stderr)
        return 1
    print(f"OK: {checked} tracked files verified.")
    return 0


if __name__ == "__main__":
    base = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(".").resolve()
    raise SystemExit(verify(base))
