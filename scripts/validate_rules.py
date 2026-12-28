#!/usr/bin/env python3
"""Validate rule JSON files (schema + effective windows). Stdlib-only.

Checks requested by audit hardening:
- missing effective date / source citation / severity
- invalid date formats or inverted windows
- duplicate rule IDs
- overlapping effective windows for identical conditions

Accepts:
- a JSON list of rules, OR
- an object with a "rules" list.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from Health.src.rule_compiler import validate_rules


def load_payload(path: Path) -> Any:
    obj = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(obj, dict) and isinstance(obj.get("rules"), list):
        return obj["rules"]
    return obj


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rules", required=True, help="Rule JSON file (list or {rules:[...]})")
    ap.add_argument("--out", help="Optional JSON report output path")
    ap.add_argument("--strict", action="store_true", help="Exit non-zero on any violation (default behavior also non-zero)")
    args = ap.parse_args(argv)

    payload = load_payload(Path(args.rules))
    report = validate_rules(payload)
    report["rules_file"] = args.rules
    out = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out:
        Path(args.out).write_text(out + "\n", encoding="utf-8")
    print(out)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
