#!/usr/bin/env python3
"""Appeal evidence-gap CLI (Item 6).

Generate an appeal "evidence gap" list from each denial/audit rule code:
for every required evidence item, show whether it is attached or missing,
and name the Keystone Health (KH) form/template that collects it.

Use case:
  python3 scripts/evidence_gap.py CLM-001 CO-16 CO-29 --attached EV-EOB EV-BILL
  python3 scripts/evidence_gap.py CLM-001 NSA_45CFR149_BALANCE_BILL \
      --attached EV-EOB --format json --out /tmp/gap.json
  python3 scripts/evidence_gap.py CLM-001 CO-29 --audit-payload audit.json \
      --attached EV-EOB

Exit codes:
  0 = success
  2 = usage/input error
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Health"))
sys.path.insert(0, str(ROOT / "Health" / "src"))

from src.evidence_gap import default_engine  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="Generate an appeal evidence-gap list from denial/audit rule codes."
    )
    ap.add_argument("claim_id", help="Opaque claim identifier.")
    ap.add_argument(
        "denial_codes",
        nargs="*",
        help="Denial/audit rule codes (e.g. CO-16 CO-29 NSA_45CFR149_BALANCE_BILL).",
    )
    ap.add_argument(
        "--attached",
        nargs="*",
        default=[],
        help="Evidence IDs already attached (e.g. EV-EOB EV-BILL).",
    )
    ap.add_argument(
        "--attached-json",
        default=None,
        help="JSON list of attached evidence IDs (alternative to --attached).",
    )
    ap.add_argument(
        "--audit-payload",
        default=None,
        help="Audit-engine output JSON; denial codes are extracted from its findings.",
    )
    ap.add_argument(
        "--format",
        choices=["json", "markdown"],
        default="markdown",
        help="Output format (default: markdown).",
    )
    ap.add_argument(
        "--out",
        default=None,
        help="Write report to this file instead of stdout.",
    )
    return ap


def main(argv=None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)

    attached: List[str] = []
    if args.attached_json:
        try:
            attached = [str(e) for e in json.loads(args.attached_json)]
        except json.JSONDecodeError as exc:
            print(json.dumps({"ok": False, "error": f"invalid --attached-json: {exc}"}))
            return 2
    else:
        attached = list(args.attached)

    engine = default_engine()

    if args.audit_payload:
        payload_path = Path(args.audit_payload)
        if not payload_path.is_file():
            print(json.dumps({"ok": False, "error": f"audit payload not found: {payload_path}"}))
            return 2
        try:
            audit_payload = json.loads(payload_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            print(json.dumps({"ok": False, "error": f"invalid audit payload JSON: {exc}"}))
            return 2
        claim_id = args.claim_id or str(audit_payload.get("record_id", "UNKNOWN"))
        result = engine.gap_from_audit_payload(claim_id, audit_payload, attached)
    else:
        if not args.denial_codes:
            ap.error("at least one denial_code is required when not using --audit-payload")
        result = engine.compute_gap(args.claim_id, args.denial_codes, attached)

    report = result.to_json() if args.format == "json" else result.to_markdown()
    if args.out:
        Path(args.out).write_text(report, encoding="utf-8")
        print(json.dumps({"ok": True, "written": str(args.out), "missing_count": result.missing_count, "complete": result.complete}))
    else:
        print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
