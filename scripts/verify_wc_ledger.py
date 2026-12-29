#!/usr/bin/env python3
"""Verify wc_replay_check JSONL hash-chain ledger (stdlib-only)."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
from typing import Any


def _fail(msg: str) -> int:
    print(f"wc_ledger_verify: FAIL: {msg}")
    return 2


def _verify_file(path: Path) -> tuple[int, int]:
    if path.is_symlink():
        raise ValueError(f"symlink refused: {path}")
    st = path.lstat()
    if not path.is_file():
        raise ValueError(f"not a regular file: {path}")
    mode = st.st_mode & 0o777
    if mode != 0o600:
        raise ValueError(f"mode {oct(mode)} != 0o600: {path}")
    prev = "0" * 64
    count = 0
    with path.open("rb") as f:
        for lineno, raw in enumerate(f, start=1):
            if not raw.strip():
                continue
            try:
                entry: dict[str, Any] = json.loads(raw.decode("utf-8"))
            except Exception as e:
                raise ValueError(f"{path}:{lineno}: invalid json: {e}") from e
            if not isinstance(entry, dict):
                raise ValueError(f"{path}:{lineno}: entry must be object")
            expected_prev = entry.get("prev_hash")
            entry_hash = entry.get("entry_hash")
            if expected_prev != prev:
                raise ValueError(f"{path}:{lineno}: prev_hash mismatch")
            if not isinstance(entry_hash, str) or len(entry_hash) != 64:
                raise ValueError(f"{path}:{lineno}: invalid entry_hash")
            base = dict(entry)
            base.pop("entry_hash", None)
            payload = json.dumps(base, sort_keys=True, separators=(",", ":")).encode("utf-8")
            calc = hashlib.sha256(prev.encode("utf-8") + b"\n" + payload).hexdigest()
            if calc != entry_hash:
                raise ValueError(f"{path}:{lineno}: entry_hash mismatch")
            prev = entry_hash
            count += 1
    return count, 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Verify wc replay ledger JSONL hash chain")
    ap.add_argument("ledger", help="Ledger JSONL file or directory containing *.jsonl")
    args = ap.parse_args(argv)
    target = Path(args.ledger)
    if target.is_symlink():
        return _fail(f"symlink refused: {target}")
    files: list[Path]
    if target.is_dir():
        files = sorted(p for p in target.iterdir() if p.suffix == ".jsonl")
        if not files:
            return _fail(f"no *.jsonl files found in {target}")
    else:
        files = [target]
    total = 0
    try:
        for p in files:
            count, _ = _verify_file(p)
            total += count
    except Exception as e:
        return _fail(str(e))
    print(f"wc_ledger_verify: ok entries={total} files={len(files)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
