#!/usr/bin/env python3
"""Validate the pinned Front-End Checklist gate (stdlib-only)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ALLOWED_PRIORITY = {"critical", "high", "medium", "low"}
ALLOWED_STATUS = {"pass", "fail", "n_a", "open"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gate", default="docs/frontend_checklist_gate.json")
    args = ap.parse_args(argv)

    path = Path(args.gate)
    obj = json.loads(path.read_text(encoding="utf-8"))
    rules = obj.get("rules")
    if not isinstance(rules, list) or not rules:
        raise SystemExit("gate.rules must be a non-empty list")

    errors: list[str] = []
    seen: set[str] = set()
    for i, rule in enumerate(rules):
        if not isinstance(rule, dict):
            errors.append(f"rules[{i}] not an object")
            continue
        rid = rule.get("id")
        prio = rule.get("priority")
        status = rule.get("status")
        if not isinstance(rid, str) or not rid:
            errors.append(f"rules[{i}] missing id")
            continue
        if rid in seen:
            errors.append(f"duplicate id: {rid}")
        seen.add(rid)
        if prio not in ALLOWED_PRIORITY:
            errors.append(f"{rid}: invalid priority {prio!r}")
        if status not in ALLOWED_STATUS:
            errors.append(f"{rid}: invalid status {status!r}")
        if status == "n_a" and not str(rule.get("justification", "")).strip():
            errors.append(f"{rid}: n_a requires justification")
        if status == "pass" and not rule.get("evidence"):
            errors.append(f"{rid}: pass requires evidence")
        if status in {"fail", "open"} and prio in {"critical", "high"}:
            errors.append(f"{rid}: release-blocking {prio} is {status}")

    print(json.dumps({"ok": not errors, "gate": str(path), "rules": len(rules), "errors": errors}, indent=2, ensure_ascii=False))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
