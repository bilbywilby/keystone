#!/usr/bin/env python3
"""Fail-closed export gate for unknowns-ledger blockers (stdlib-only).

Purpose:
  Block appeal/IDR export when unresolved UNVERIFIED_CONTRACT_TERM HARD_BLOCKs remain.
  Optionally applies VoB patches (materialized in-memory) before gating.

Exit codes:
  0 = export allowed (no unresolved HARD_BLOCKs)
  1 = blocked (unresolved HARD_BLOCKs or validation failure)
  2 = I/O/usage error

Examples:
  python3 scripts/gate_unknowns_export.py --ledger unknowns.jsonl
  python3 scripts/gate_unknowns_export.py --ledger unknowns.jsonl --patches patches.jsonl --allow-evidence-sha256 <sha256>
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

from unknowns_ledger import load_jsonl, unresolved_hard_blocks  # noqa: E402
from unknowns_ledger_patch import load_patches_jsonl, apply_patches  # noqa: E402


def _refuse_bad_path(p: Path) -> None:
    if p.exists() and (p.is_symlink() or not p.is_file()):
        raise ValueError(f"refusing non-regular/symlink path: {p}")
    if not p.exists():
        raise ValueError(f"missing file: {p}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ledger", required=True, type=Path)
    ap.add_argument("--patches", type=Path)
    ap.add_argument("--allow-evidence-sha256", action="append", default=[])
    ap.add_argument("--json", action="store_true", help="Emit JSON receipt to stdout")
    args = ap.parse_args(argv)

    try:
        _refuse_bad_path(args.ledger)
        ledger = load_jsonl(args.ledger)
        patches = []
        if args.patches is not None:
            _refuse_bad_path(args.patches)
            patches = load_patches_jsonl(args.patches)
        allowed = set(args.allow_evidence_sha256) if args.allow_evidence_sha256 else None
        materialized = apply_patches(ledger, patches, allowed_evidence_sha256s=allowed) if patches else ledger
        hard = unresolved_hard_blocks(materialized)
    except Exception as exc:
        msg = str(exc)
        print(f"ERROR: {msg}", file=sys.stderr)
        return 2 if isinstance(exc, (OSError, IOError, json.JSONDecodeError)) or "missing file" in msg or "refusing" in msg else 1

    receipt = {
        "ok": len(hard) == 0,
        "ledger_records": len(ledger),
        "patch_records": len(patches),
        "materialized_records": len(materialized),
        "unresolved_hard_block_count": len(hard),
        "unresolved_hard_block_ids": [r.get("blocker_id") for r in hard],
    }
    if args.json:
        sys.stdout.write(json.dumps(receipt, sort_keys=True) + "\n")
    else:
        if receipt["ok"]:
            print(f"OK: export allowed (unresolved_hard_blocks=0, records={len(materialized)})")
        else:
            print(f"GATE_BLOCKED: unresolved_hard_blocks={len(hard)}", file=sys.stderr)
            for bid in receipt["unresolved_hard_block_ids"]:
                print(f" - {bid}", file=sys.stderr)

    return 0 if receipt["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
