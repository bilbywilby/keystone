#!/usr/bin/env python3
# ==============================================================================
# Health/src/make_plain_report.py
# Plain-English Markdown report generator for audit JSON (stdlib-only)
# ------------------------------------------------------------------------------
# Purpose:
#   Creates a printable/shareable Markdown report from an audit-output JSON file.
#   Designed for Peepaw/Meemaw: plain language, amounts, issues, next steps.
#
# Usage:
#   python3 Health/src/make_plain_report.py input.json -o report.md
#   python3 Health/src/make_plain_report.py input.json --json
# ==============================================================================

from __future__ import annotations

import argparse
import json
import os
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
        raise ValueError("UTF-8 BOM not allowed")
    data = json.loads(raw)
    if isinstance(data, dict):
        return [data]
    if isinstance(data, list):
        return [x for x in data if isinstance(x, dict)]
    raise ValueError("Expected JSON object or list of objects")


def _amt(v: Any) -> str:
    if isinstance(v, int) and not isinstance(v, bool):
        # could be cents or dollars in raw fixtures; prefer cents formatting when large
        return _money(v)
    if isinstance(v, float) and not isinstance(v, bool):
        return f"${v:,.2f}"
    return "unknown"

def _render(payload: dict[str, Any], source: str) -> str:
    is_raw = "claim_summary" not in payload and "findings" not in payload and ("claim_id" in payload or "billed_amount" in payload)
    lines = []
    lines.append(f"# Plain-English Claim Report")
    lines.append("")
    lines.append(f"- **Source file:** `{source}`")

    if is_raw:
        record_id = payload.get("record_id") or payload.get("claim_id") or "Unknown claim"
        billed = payload.get("billed_cents") if "billed_cents" in payload else payload.get("billed_amount")
        allowed = payload.get("allowed_cents") if "allowed_cents" in payload else payload.get("allowed_amount")
        paid = payload.get("paid_cents") if "paid_cents" in payload else payload.get("paid_amount")
        denial = payload.get("denial_reason") or payload.get("denial_reason_code")
        lines.append(f"- **Claim:** {record_id}")
        lines.append(f"- **Date of service:** {payload.get('service_date', 'unknown')}")
        lines.append("")
        lines.append("## Money")
        lines.append("")
        lines.append(f"- Billed: **{_amt(billed)}**")
        lines.append(f"- Allowed/Plan amount: **{_amt(allowed)}**")
        lines.append(f"- Paid: **{_amt(paid)}**")
        lines.append("")
        lines.append("## Problems found")
        lines.append("")
        if denial:
            lines.append(f"- The claim was denied or needs review: **{denial}**")
            lines.append("- What to do next: Ask the provider/payer for the denial reason in writing, check the date, and gather your EOB/bill.")
        else:
            lines.append("No problems were listed in this file.")
            lines.append("")
    else:
        meta = payload.get("metadata", {}) if isinstance(payload.get("metadata"), dict) else {}
        summary = payload.get("claim_summary", {}) if isinstance(payload.get("claim_summary"), dict) else {}
        findings = payload.get("findings", []) if isinstance(payload.get("findings"), list) else []
        record_id = payload.get("record_id") or meta.get("record_id") or "Unknown claim"
        lines.append(f"- **Claim:** {record_id}")
        lines.append(f"- **Date of service:** {summary.get('dos_start', 'unknown')} to {summary.get('dos_end', 'unknown')}")
        lines.append("")
        lines.append("## Money")
        lines.append("")
        lines.append(f"- Billed: **{_money(summary.get('billed_cents'))}**")
        lines.append(f"- Allowed: **{_money(summary.get('allowed_cents'))}**")
        lines.append(f"- Paid: **{_money(summary.get('paid_cents'))}**")
        lines.append(f"- Patient may owe (per record): **{_money(summary.get('patient_resp_cents'))}**")
        lines.append(f"- Amount in question: **{_money(summary.get('disputed_delta_cents'))}**")
        lines.append("")
        lines.append("## Problems found")
        lines.append("")
        if not findings:
            lines.append("No problems were listed in this file.")
        else:
            for i, f in enumerate(findings, 1):
                if not isinstance(f, dict):
                    continue
                lines.append(f"### {i}. [{f.get('severity','UNKNOWN')}] {f.get('title','Issue')}")
                lines.append("")
                lines.append(f"- **What it means:** {f.get('summary','(no summary)')}")
                lines.append(f"- **What to do next:** {f.get('required_action','Gather documents and ask for a written explanation.')}")
                if f.get('statute_citation'):
                    lines.append(f"- **Rule/reference:** {f.get('statute_citation')}")
                if f.get('exhibit_ids'):
                    lines.append(f"- **Evidence to gather:** {', '.join(map(str, f.get('exhibit_ids', [])))}")
                lines.append("")

    lines.append("## What to gather")
    lines.append("")
    for item in [
        "EOB (insurance explanation) and the bill",
        "Claim number and date of service",
        "Denial code/reason and any letters",
        "Proof of submission/authorization (if relevant)",
        "Notes from phone calls (date, person, reference number)",
    ]:
        lines.append(f"- [ ] {item}")
    lines.append("")
    lines.append("## Safety note")
    lines.append("")
    lines.append("This report is for organizing information only. It is not legal or medical advice. Do not share SSNs, full DOBs, or full medical records in public places.")
    lines.append("")
    return "\n".join(lines)


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="make_plain_report.py")
    ap.add_argument("input", help="Audit JSON file")
    ap.add_argument("-o", "--output", help="Output Markdown file (default: <input>.report.md)")
    ap.add_argument("--json", action="store_true", dest="emit_json", help="Emit JSON receipt to stdout")
    args = ap.parse_args(argv)

    src = Path(args.input)
    out = Path(args.output) if args.output else src.with_suffix(".report.md")
    try:
        payloads = _load(src)
    except Exception as exc:
        msg = f"Could not read input: {exc}"
        if args.emit_json:
            sys.stdout.write(json.dumps({"ok": False, "error": msg}) + "\n")
        else:
            sys.stderr.write(msg + "\n")
        return 1

    report = "\n\n---\n\n".join(_render(p, str(src)) for p in payloads)
    _atomic_write(out, report + "\n")
    receipt = {"ok": True, "input": str(src), "output": str(out), "records": len(payloads)}
    if args.emit_json:
        sys.stdout.write(json.dumps(receipt) + "\n")
    else:
        sys.stderr.write(f"OK wrote report: {out}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
