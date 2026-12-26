#!/usr/bin/env python3
"""Deterministic PA/Medicare/Pennie appeal & transition deadline calculator (stdlib-only).

Purpose:
  Compute key deadlines from a known anchor date using documented PA/Medicare/Pennie rules.
  No network. No PII. Verify against the actual notice.
Use case:
  python3 scripts/pa_appeal_deadlines.py --program MEDICAID_MA --event eligibility_appeal --notice-date 2027-01-10
  python3 scripts/pa_appeal_deadlines.py --program MEDICARE_ORIGINAL --event mac_redetermination --notice-date 2027-01-10 --anchor receipt_presumed_5d
"""

from __future__ import annotations

import argparse
import json
from datetime import date, timedelta


def add_days(d: date, days: int) -> date:
    return d + timedelta(days=days)


def add_months(d: date, months: int) -> date:
    # Calendar-month add (clamp day to month end) for real-world notice math.
    y = d.year + (d.month - 1 + months) // 12
    m = (d.month - 1 + months) % 12 + 1
    # clamp day
    import calendar
    last = calendar.monthrange(y, m)[1]
    day = min(d.day, last)
    return date(y, m, day)


RULES = {
    ("MEDICAID_MA", "eligibility_appeal"): {"days": 30, "anchor": "notice_date", "basis": "NOTICE_DATE", "citation": "55 Pa. Code § 275.3(b)", "note": "File within 30 days of written notice date."},
    ("CHIP", "eligibility_appeal"): {"days": 30, "anchor": "notice_date", "basis": "NOTICE_DATE", "citation": "55 Pa. Code § 275.3(b)", "note": "File within 30 days of written notice date."},
    ("MEDICAID_MA", "aid_paid_pending"): {"days": 10, "anchor": "notice_date", "basis": "NOTICE_DATE", "citation": "55 Pa. Code § 275.4", "note": "Request before action effective date; notices often use 10-15 day advance window. Use the notice's effective date."},
    ("MEDICAID_MA", "missed_renewal_reopening"): {"days": 90, "anchor": "termination_date", "basis": "EFFECTIVE_DATE", "citation": "42 CFR § 435.916(a)(3)(iii)", "note": "Submit late renewal packet within 90 days post-termination."},
    ("CHIP", "missed_renewal_reopening"): {"days": 90, "anchor": "termination_date", "basis": "EFFECTIVE_DATE", "citation": "42 CFR § 435.916 (MA analogy; verify CHIP notice)", "note": "Verify current CHIP reopening instructions on notice."},
    ("PENNIE", "sep_loss_of_coverage"): {"days": 60, "anchor": "coverage_end_date", "basis": "EFFECTIVE_DATE", "citation": "Pennie/ACA SEP rules (verify current)", "note": "60 days before or after coverage end date; confirm exact SEP type on Pennie."},
    ("PENNIE", "external_review"): {"months": 4, "anchor": "final_adverse_determination_date", "basis": "FINAL_DETERMINATION_DATE", "citation": "40 P.S. § 991.2164e; 45 CFR § 147.136", "note": "4 months from Final Adverse Benefit Determination to PID external review."},
    ("MEDICARE_ORIGINAL", "mac_redetermination"): {"days": 120, "anchor": "receipt_presumed_5d", "basis": "RECEIPT_DATE_PRESUMED_5D", "citation": "42 CFR § 405.942", "note": "120 days from receipt; receipt presumed 5 days after notice unless rebutted."},
    ("MEDICARE_ORIGINAL", "qic_reconsideration"): {"days": 180, "anchor": "receipt_presumed_5d", "basis": "RECEIPT_DATE_PRESUMED_5D", "citation": "42 CFR Part 405 Subpart I (QIC)", "note": "180 days from receipt of redetermination; presumed 5-day mail rule applies unless rebutted."},
    ("MEDICARE_ORIGINAL", "alj_hearing"): {"days": 60, "anchor": "receipt_presumed_5d", "basis": "RECEIPT_DATE_PRESUMED_5D", "citation": "Medicare AIC/ALJ rules; AIC $200 (2026/2027)", "note": "60 days from receipt of QIC decision; AIC threshold $200 for Level 3 (2026/2027)."},
    ("MEDICARE_ORIGINAL", "federal_court"): {"days": 60, "anchor": "receipt_presumed_5d", "basis": "RECEIPT_DATE_PRESUMED_5D", "citation": "Medicare Level 5; AIC $2000 on/after 2027-01-01", "note": "60 days from receipt; AIC $2,000 for requests filed on/after 2027-01-01."},
}


def compute(program: str, event: str, anchor_date: date, anchor: str | None = None) -> dict:
    key = (program, event)
    if key not in RULES:
        raise KeyError(f"unsupported rule: {program}/{event}")
    rule = dict(RULES[key])
    used_anchor = anchor or rule["anchor"]
    base = anchor_date
    if used_anchor == "receipt_presumed_5d":
        base = add_days(anchor_date, 5)
    due = add_days(base, rule["days"]) if "days" in rule else add_months(base, rule["months"])
    return {
        "program": program,
        "event": event,
        "input_anchor_date": anchor_date.isoformat(),
        "anchor_used": used_anchor,
        "clock_basis": rule["basis"],
        "base_date": base.isoformat(),
        "due_date": due.isoformat(),
        "window": (f"{rule['days']} days" if "days" in rule else f"{rule['months']} months"),
        "citation": rule["citation"],
        "note": rule["note"],
        "safety": ["No PII. Verify against the actual notice and current rules.", "If mail receipt is disputed/rebutted, use actual receipt evidence."],
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--program", required=True)
    ap.add_argument("--event", required=True)
    ap.add_argument("--notice-date", required=True, help="Anchor date (YYYY-MM-DD). For receipt-presumed rules, pass notice date.")
    ap.add_argument("--anchor", default=None, help="Override anchor (e.g. notice_date, receipt_presumed_5d, termination_date, coverage_end_date, final_adverse_determination_date)")
    ap.add_argument("--list", action="store_true", help="List supported program/event rules")
    args = ap.parse_args(argv)

    if args.list:
        print(json.dumps([{"program":k[0],"event":k[1],**v} for k,v in sorted(RULES.items())], indent=2, ensure_ascii=False))
        return 0
    try:
        d = date.fromisoformat(args.notice_date)
    except ValueError as e:
        print(json.dumps({"ok": False, "error": str(e)})); return 2
    try:
        out = compute(args.program, args.event, d, args.anchor)
    except KeyError as e:
        print(json.dumps({"ok": False, "error": str(e), "supported": [f"{k[0]}/{k[1]}" for k in RULES]})); return 2
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
