#!/usr/bin/env python3
"""Verify a hash-chained JSONL audit ledger (stdlib-only).

Exit codes:
  0 = OK
  2 = CORRUPT_TAIL (invalid JSON / blank line / malformed record)
  3 = CHAIN_MISMATCH (prev_hash or entry_hash mismatch)
  1 = usage/runtime error
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from wildcards.hash_chain import verify_chain_file  # noqa: E402

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_CORRUPT_TAIL = 2
EXIT_CHAIN_MISMATCH = 3


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Verify SHA-256 hash-chained JSONL audit ledger.")
    p.add_argument("ledger", help="Path to JSONL ledger file")
    args = p.parse_args(argv)

    path = Path(args.ledger)
    if not path.exists():
        print(json.dumps({"ok": False, "code": "ERROR", "reason": f"missing file: {path}"}, sort_keys=True))
        return EXIT_ERROR
    ok, code, reason = verify_chain_file(path)
    print(json.dumps({"ok": ok, "code": code, "reason": reason, "ledger": str(path)}, sort_keys=True))
    if ok:
        return EXIT_OK
    if code == "CORRUPT_TAIL":
        return EXIT_CORRUPT_TAIL
    if code == "CHAIN_MISMATCH":
        return EXIT_CHAIN_MISMATCH
    return EXIT_ERROR


if __name__ == "__main__":
    raise SystemExit(main())
