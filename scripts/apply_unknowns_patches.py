#!/usr/bin/env python3
"""Apply UNVERIFIED_CONTRACT_TERM VoB patches to an unknowns ledger (stdlib-only).

Purpose:
  Validate and apply append-only patch records to a blocker ledger, producing a
  materialized (new) ledger JSONL. Original ledger is never modified.

Exit codes:
  0 = success
  1 = validation/CAS/gate failure
  2 = I/O/usage error

Examples:
  python3 scripts/apply_unknowns_patches.py --ledger unknowns_ledger.jsonl --patches unknowns_patches.jsonl --out resolved.jsonl
  python3 scripts/apply_unknowns_patches.py --ledger unknowns_ledger.jsonl --patches unknowns_patches.jsonl --out resolved.jsonl --fail-on-hard-block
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

from unknowns_ledger import load_jsonl as load_ledger  # noqa: E402
from unknowns_ledger_patch import load_patches_jsonl, apply_patches  # noqa: E402

RESOLVED = {"VERIFIED_BY_VOB", "DOCUMENT_INGESTED", "WAIVED_WITH_NOTE"}


def _refuse_bad_path(p: Path) -> None:
    if p.is_symlink() or (p.exists() and not p.is_file()):
        raise ValueError(f"refusing non-regular/symlink path: {p}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ledger", required=True, type=Path)
    ap.add_argument("--patches", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--fail-on-hard-block", action="store_true")
    ap.add_argument("--allow-evidence-sha256", action="append", default=[])
    args = ap.parse_args(argv)

    try:
        for p in (args.ledger, args.patches):
            _refuse_bad_path(p)
        _refuse_bad_path(args.out)
        ledger = load_ledger(args.ledger)
        patches = load_patches_jsonl(args.patches)
        allowed = set(args.allow_evidence_sha256) if args.allow_evidence_sha256 else None
        materialized = apply_patches(ledger, patches, allowed_evidence_sha256s=allowed)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2 if isinstance(exc, (OSError, IOError, json.JSONDecodeError)) else 1

    unresolved_hard = [r for r in materialized if r.get("blocking_severity") == "HARD_BLOCK" and r.get("resolution_status") not in RESOLVED]
    if args.fail_on_hard_block and unresolved_hard:
        print(f"GATE_BLOCKED: {len(unresolved_hard)} unresolved HARD_BLOCK record(s)", file=sys.stderr)
        return 1

    try:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        tmp = args.out.with_suffix(args.out.suffix + ".tmp")
        with tmp.open("w", encoding="utf-8") as fh:
            for rec in materialized:
                fh.write(json.dumps(rec, sort_keys=True, separators=(",", ":")) + "\n")
        tmp.replace(args.out)
    except Exception as exc:
        print(f"ERROR: failed to write output: {exc}", file=sys.stderr)
        return 2

    print(f"OK: applied {len(patches)} patch(es) to {len(ledger)} blocker(s); unresolved_hard_blocks={len(unresolved_hard)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
