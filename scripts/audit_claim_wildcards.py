#!/usr/bin/env python3
"""Run wildcard claim-audit checks on a JSON claim file (stdlib-only).

Usage:
  python3 scripts/audit_claim_wildcards.py claim.json
  python3 scripts/audit_claim_wildcards.py claim.json --salt-file /path/to/salt.bin
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from wildcards.claim_audit import audit_claim  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Audit a claim JSON using wildcard guards (review signals only).")
    p.add_argument("claim_json", help="Path to a JSON object (single claim).")
    p.add_argument("--salt-file", help="Optional salt file for PII redaction preview (bytes read as-is).")
    p.add_argument("--pretty", action="store_true", help="Pretty-print JSON.")
    args = p.parse_args(argv)

    claim = json.loads(Path(args.claim_json).read_text(encoding="utf-8"))
    salt = Path(args.salt_file).read_bytes() if args.salt_file else None
    report = audit_claim(claim, salt=salt)
    text = json.dumps(report, indent=2, ensure_ascii=False) if args.pretty else json.dumps(report, sort_keys=True, ensure_ascii=False)
    print(text)
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
