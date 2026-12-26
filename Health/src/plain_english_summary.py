#!/usr/bin/env python3
# ==============================================================================
# Health/src/plain_english_summary.py
# Plain-English summary for Keystone Health audit-output JSON (stdlib-only)
# ------------------------------------------------------------------------------
# Purpose:
#   Reads an audit-output JSON file (or list) and prints a simple, non-technical
#   summary: what was billed/paid/owed, what problems were found, and what to do.
#
# Usage:
#   python3 Health/src/plain_english_summary.py Health/fixtures/claim_fixtures_nsa_oon.json
# ==============================================================================

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


def _money(cents: Any) -> str:
    if isinstance(cents, int) and not isinstance(cents, bool):
        return f"${cents/100:,.2f}"
    return "unknown"


def _load(path: Path) -> list[dict[str, Any]]:
    raw = path.read_text(encoding="utf-8")
    if raw.startswith("\ufeff"):
        raise ValueError("File has a hidden BOM marker; please save as plain UTF-8.")
    data = json.loads(raw)
    if isinstance(data, dict):
        return [data]
    if isinstance(data, list):
        return [x for x in data if isinstance(x, dict)]
    raise ValueError("Expected a JSON object or a list of JSON objects.")


def summarize(payload: dict[str, Any]) -> str:
    lines: list[str] = []

    # Raw claim record shape (simple input fixture)
    if "claim_summary" not in payload and "findings" not in payload and ("claim_id" in payload or "billed_amount" in payload):
        record_id = payload.get("record_id") or payload.get("claim_id") or "Unknown claim"
        lines.append(f"Claim: {record_id}")
        lines.append(f"  Date of service: {payload.get('service_date', 'unknown')}")
        billed = payload.get("billed_cents") if "billed_cents" in payload else payload.get("billed_amount")
        allowed = payload.get("allowed_cents") if "allowed_cents" in payload else payload.get("allowed_amount")
        paid = payload.get("paid_cents") if "paid_cents" in payload else payload.get("paid_amount")
        # raw fixtures may use dollars-as-number; show as-is if not cents
        def amt(v):
            if isinstance(v, int) and not isinstance(v, bool):
                # heuristic: cents fields or large ints
                return _money(v)
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                return f"${float(v):,.2f}"
            return "unknown"
        lines.append(f"  Billed: {amt(billed)}")
        lines.append(f"  Allowed/Plan amount: {amt(allowed)}")
        lines.append(f"  Paid: {amt(paid)}")
        denial = payload.get("denial_reason") or payload.get("denial_reason_code")
        lines.append("")
        if denial:
            lines.append("Problem found:")
            lines.append(f"  - The claim was denied or needs review: {denial}")
            lines.append("  What to do next: Ask the provider/payer for the denial reason in writing, check the date, and gather your EOB/bill.")
        else:
            lines.append("Problems found: none listed in this file.")
        return "\n".join(lines)

    meta = payload.get("metadata", {}) if isinstance(payload.get("metadata"), dict) else {}
    summary = payload.get("claim_summary", {}) if isinstance(payload.get("claim_summary"), dict) else {}
    findings = payload.get("findings", []) if isinstance(payload.get("findings"), list) else []

    record_id = payload.get("record_id") or meta.get("record_id") or "Unknown claim"
    lines.append(f"Claim: {record_id}")
    lines.append(f"  Date of service: {summary.get('dos_start', 'unknown')} to {summary.get('dos_end', 'unknown')}")
    lines.append(f"  Billed: {_money(summary.get('billed_cents'))}")
    lines.append(f"  Allowed: {_money(summary.get('allowed_cents'))}")
    lines.append(f"  Paid: {_money(summary.get('paid_cents'))}")
    lines.append(f"  Patient may owe (per record): {_money(summary.get('patient_resp_cents'))}")
    lines.append(f"  Amount in question: {_money(summary.get('disputed_delta_cents'))}")
    lines.append("")

    if not findings:
        lines.append("Problems found: none listed.")
        return "\n".join(lines)

    lines.append(f"Problems found ({len(findings)}):")
    for i, f in enumerate(findings, 1):
        if not isinstance(f, dict):
            continue
        title = f.get("title") or "Issue"
        sev = f.get("severity") or "UNKNOWN"
        plain = f.get("summary") or ""
        action = f.get("required_action") or "Gather documents and ask for a written explanation."
        lines.append(f"  {i}. [{sev}] {title}")
        if plain:
            lines.append(f"     What it means: {plain}")
        lines.append(f"     What to do next: {action}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if not args or args[0] in {"-h", "--help"}:
        print("Usage: python3 Health/src/plain_english_summary.py <audit_json_file>")
        return 0 if args else 2
    path = Path(args[0])
    try:
        payloads = _load(path)
    except Exception as exc:
        sys.stderr.write(f"Could not read file: {exc}\n")
        return 1
    for idx, payload in enumerate(payloads):
        if idx:
            print("\n" + "-" * 40 + "\n")
        print(summarize(payload))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
