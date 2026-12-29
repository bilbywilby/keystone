#!/usr/bin/env python3
"""Validate golden real-world wildcard fixtures (stdlib-only)."""
from __future__ import annotations
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from wildcards.wc_api import SUPPORTED_ACTIONS

EXPECTED_ORDER = [
    ("wc-ex-01-eob-mismatch", "contradiction_detector"),
    ("wc-ex-02-oon-estimate", "wc06_oon"),
    ("wc-ex-03-unverified-term", "dispute_letter_compose"),
    ("wc-ex-04-statutory-window", "statutory_window"),
    ("wc-ex-05-pii-export-gate", "disclosure_preflight"),
]


def validate_jsonl(path: Path) -> list[str]:
    errors: list[str] = []
    if not path.is_file():
        return [f"Missing fixture file: {path}"]
    allowed = set(SUPPORTED_ACTIONS)
    lines = path.read_text(encoding="utf-8").splitlines()
    if len(lines) != 5:
        errors.append(f"Expected exactly 5 JSONL records, got {len(lines)}")
    seen = []
    for idx, raw in enumerate(lines, start=1):
        try:
            obj = json.loads(raw)
        except Exception as e:
            errors.append(f"Line {idx}: invalid JSON ({e})")
            continue
        if not isinstance(obj, dict):
            errors.append(f"Line {idx}: root must be object")
            continue
        for key in ("case_id", "workflow", "action", "input", "expected"):
            if key not in obj:
                errors.append(f"Line {idx}: missing key {key}")
        action = obj.get("action")
        if action not in allowed:
            errors.append(f"Line {idx}: action not in wc_api.SUPPORTED_ACTIONS: {action!r}")
        secondary = obj.get("secondary_action")
        if secondary is not None and secondary not in allowed:
            errors.append(f"Line {idx}: secondary_action not in wc_api.SUPPORTED_ACTIONS: {secondary!r}")
        expected = obj.get("expected")
        if not isinstance(expected, dict) or not isinstance(expected.get("fail_closed"), bool):
            errors.append(f"Line {idx}: expected.fail_closed must be bool")
        seen.append((str(obj.get("case_id")), str(obj.get("action"))))
    if seen != EXPECTED_ORDER:
        errors.append(f"Fixture sequence mismatch: {seen}")
    return errors


def main(argv: list[str]) -> int:
    target = Path(argv[1]) if len(argv) > 1 else Path("tests/fixtures/wildcards_real_world_examples.jsonl")
    errors = validate_jsonl(target)
    if errors:
        for e in errors:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1
    print(f"OK: validated {target} (5 workflows, actions checked against wc_api.SUPPORTED_ACTIONS)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
