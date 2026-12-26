#!/usr/bin/env python3
"""Validate UNVERIFIED_CONTRACT_TERM JSONL ledgers (stdlib-only, fail-closed).

Purpose:
  Validate unknowns_ledger.jsonl records and optionally gate on unresolved HARD_BLOCKs.

Exit codes:
  0 = valid (and no unresolved HARD_BLOCKs when --fail-on-hard-block)
  1 = gate/validation failure (schema/policy violation or unresolved HARD_BLOCK)
  2 = usage/input error (file unreadable, bad JSON line, etc.)

Examples:
  python3 scripts/validate_unknowns_jsonl.py unknowns_ledger.jsonl
  python3 scripts/validate_unknowns_jsonl.py --fail-on-hard-block unknowns_ledger.jsonl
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

from unknowns_ledger import validate_blocker  # noqa: E402

RESOLVED = {"VERIFIED_BY_VOB", "DOCUMENT_INGESTED", "WAIVED_WITH_NOTE"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("ledger_path", type=Path)
    ap.add_argument("--fail-on-hard-block", action="store_true")
    args = ap.parse_args(argv)

    path = args.ledger_path
    try:
        if path.is_symlink() or not path.is_file():
            print(f"ERROR: refusing non-regular/symlink path: {path}", file=sys.stderr)
            return 2
        text = path.read_text(encoding="utf-8")
    except Exception as exc:
        print(f"ERROR: failed to read {path}: {exc}", file=sys.stderr)
        return 2

    errors = []
    records = []
    seen_ids = set()
    for line_no, raw in enumerate(text.splitlines(), start=1):
        if not raw.strip():
            continue
        try:
            rec = json.loads(raw)
        except Exception as exc:
            errors.append(f"line {line_no} [json]: invalid JSON: {exc}")
            continue
        if not isinstance(rec, dict):
            errors.append(f"line {line_no} [root]: JSONL entry must be an object")
            continue
        rec_errors = validate_blocker(rec)
        for e in rec_errors:
            errors.append(f"line {line_no} [{e}]: invalid")
        allowed = {"schema_version","blocker_id","code","run_id","claim_token","rating_area","artifact_type","term_domain","statute_context","blocking_severity","resolution_status","fallback_policy_used","manifest_sha256","recorded_at_utc","impacted_line_indices","estimated_exposure_cents","vob_prompt_key"}
        extra = sorted(set(rec.keys()) - allowed)
        if extra:
            errors.append(f"line {line_no} [extra]: unknown keys: {','.join(extra)}")
        bid = rec.get("blocker_id")
        if isinstance(bid, str):
            if bid in seen_ids:
                errors.append(f"line {line_no} [blocker_id]: duplicate blocker_id: {bid}")
            seen_ids.add(bid)
        records.append(rec)

    if errors:
        for e in errors:
            print(e, file=sys.stderr)
        return 1

    open_hard = [r for r in records if r.get("blocking_severity") == "HARD_BLOCK" and r.get("resolution_status") not in RESOLVED]
    if args.fail_on_hard_block and open_hard:
        print(f"GATE_BLOCKED: {len(open_hard)} unresolved HARD_BLOCK record(s)", file=sys.stderr)
        return 1

    print(f"OK: validated {len(records)} record(s), open_hard_blocks={len(open_hard)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
