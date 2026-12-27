#!/usr/bin/env python3
"""Evaluate statute/rule JSON against facts with effective-date gating (stdlib-only)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from Health.src.rule_compiler import load_rules, evaluate_rule


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rules", required=True)
    ap.add_argument("--facts", required=True)
    ap.add_argument("--date", required=True, help="Service/event date YYYY-MM-DD")
    args = ap.parse_args(argv)
    rules = load_rules(json.loads(Path(args.rules).read_text(encoding="utf-8")))
    facts = json.loads(Path(args.facts).read_text(encoding="utf-8"))
    results = [evaluate_rule(r, on_date=args.date, facts=facts) for r in rules]
    print(json.dumps({"ok": True, "date": args.date, "results": results}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
