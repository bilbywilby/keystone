#!/usr/bin/env python3
"""Compact an unknowns ledger into open/resolved JSONL files (stdlib-only).

Purpose:
  Split UNVERIFIED_CONTRACT_TERM ledger into open and resolved files atomically.

Exit codes:
  0 = success
  1 = validation failure
  2 = I/O/usage error

Examples:
  python3 scripts/compact_unknowns_ledger.py --ledger unknowns.jsonl --open-out open.jsonl --resolved-out resolved.jsonl
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "Health" / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from unknowns_ledger import compact_jsonl  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ledger", required=True, type=Path)
    ap.add_argument("--open-out", required=True, type=Path)
    ap.add_argument("--resolved-out", required=True, type=Path)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    try:
        counts = compact_jsonl(source=args.ledger, open_out=args.open_out, resolved_out=args.resolved_out)
    except Exception as exc:
        msg = str(exc)
        print(f"ERROR: {msg}", file=sys.stderr)
        bad = isinstance(exc, (OSError, IOError, json.JSONDecodeError)) or "refusing" in msg or "non-regular" in msg
        return 2 if bad else 1

    receipt = {"ok": True, "source": str(args.ledger), **counts}
    if args.json:
        sys.stdout.write(json.dumps(receipt, sort_keys=True) + "\n")
    else:
        print(f"OK: compacted ledger open={counts['open']} resolved={counts['resolved']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
