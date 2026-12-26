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
import calendar as _calendar
from pathlib import Path


def add_days(d: date, days: int) -> date:
    return d + timedelta(days=days)


def add_months(d: date, months: int) -> date:
    # Calendar-month add (clamp day to month end) for real-world notice math.
    y = d.year + (d.month - 1 + months) // 12
    m = (d.month - 1 + months) % 12 + 1
    last = _calendar.monthrange(y, m)[1]
    day = min(d.day, last)
    return date(y, m, day)


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    # weekday: Mon=0..Sun=6; n=1..4 or -1 for last
    if n == -1:
        last = date(year, month, _calendar.monthrange(year, month)[1])
        delta = (last.weekday() - weekday) % 7
        return last - timedelta(days=delta)
    first = date(year, month, 1)
    delta = (weekday - first.weekday()) % 7
    return first + timedelta(days=delta + 7 * (n - 1))


def us_federal_observed_holidays(year: int) -> set[date]:
    # Minimal observed-US-federal set for deadline rollover (deterministic, stdlib-only).
    # Includes: New Year, MLK, Presidents, Memorial, Juneteenth, Independence, Labor,
    # Columbus/Indigenous Peoples (federal), Veterans, Thanksgiving, Christmas.
    out = set()
    def observe(d: date) -> date:
        if d.weekday() == 5:  # Sat
            return d - timedelta(days=1)
        if d.weekday() == 6:  # Sun
            return d + timedelta(days=1)
        return d
    out.add(observe(date(year, 1, 1)))   # New Year's
    out.add(_nth_weekday(year, 1, 0, 3))  # MLK Day (Mon)
    out.add(_nth_weekday(year, 2, 0, 3))  # Presidents Day
    out.add(_nth_weekday(year, 5, 0, -1)) # Memorial Day
    out.add(observe(date(year, 6, 19)))   # Juneteenth
    out.add(observe(date(year, 7, 4)))    # Independence Day
    out.add(_nth_weekday(year, 9, 0, 1))  # Labor Day
    out.add(_nth_weekday(year, 10, 0, 2)) # Columbus Day
    out.add(observe(date(year, 11, 11)))  # Veterans Day
    out.add(_nth_weekday(year, 11, 3, 4)) # Thanksgiving
    out.add(observe(date(year, 12, 25)))  # Christmas
    # New Year's observed can fall in prior/next year; handled by caller checking year window.
    return out


def load_closure_dates(path: Path | None) -> set[date]:
    if path is None or not path.exists() or path.is_symlink() or not path.is_file():
        return set()
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return set()
    closures = obj.get("closures", []) if isinstance(obj, dict) else []
    out: set[date] = set()
    for item in closures:
        if not isinstance(item, dict):
            continue
        ds = item.get("date")
        if isinstance(ds, str):
            try:
                out.add(date.fromisoformat(ds))
            except ValueError:
                pass
    return out


def is_business_day(d: date, extra_closures: set[date] | None = None) -> bool:
    if d.weekday() >= 5:
        return False
    hols = us_federal_observed_holidays(d.year)
    # also consider observed New Year from next/prev year boundary
    hols |= us_federal_observed_holidays(d.year - 1)
    hols |= us_federal_observed_holidays(d.year + 1)
    if extra_closures:
        hols |= extra_closures
    return d not in hols


def roll_forward_business_day(d: date, extra_closures: set[date] | None = None) -> date:
    cur = d
    for _ in range(14):  # safety bound
        if is_business_day(cur, extra_closures):
            return cur
        cur = cur + timedelta(days=1)
    return cur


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


def compute(program: str, event: str, anchor_date: date, anchor: str | None = None, roll_forward: str = "none", closures_file: str | None = None) -> dict:
    key = (program, event)
    if key not in RULES:
        raise KeyError(f"unsupported rule: {program}/{event}")
    rule = dict(RULES[key])
    used_anchor = anchor or rule["anchor"]
    base = anchor_date
    if used_anchor == "receipt_presumed_5d":
        base = add_days(anchor_date, 5)
    due = add_days(base, rule["days"]) if "days" in rule else add_months(base, rule["months"])
    extra = load_closure_dates(Path(closures_file)) if closures_file else set()
    due_adjusted = roll_forward_business_day(due, extra) if roll_forward == "business_day" else due
    return {
        "program": program,
        "event": event,
        "input_anchor_date": anchor_date.isoformat(),
        "anchor_used": used_anchor,
        "clock_basis": rule["basis"],
        "base_date": base.isoformat(),
        "due_date": due.isoformat(),
        "due_date_adjusted": due_adjusted.isoformat(),
        "roll_forward": roll_forward,
        "closures_file": closures_file or "",
        "extra_closures_loaded": len(extra) if roll_forward == "business_day" else 0,
        "window": (f"{rule['days']} days" if "days" in rule else f"{rule['months']} months"),
        "citation": rule["citation"],
        "note": rule["note"],
        "filing_model": {
            "mailbox_rule_note": "If filed by mail, use postmark/certificate-of-mailing evidence when available; verify program-specific mailbox-rule acceptance. Do not guess receipt without evidence.",
            "pa_state_closure_note": "PA state office closures/holiday schedules may affect in-person/agency-received filings; verify current PA/DHS/CMS/PID closure guidance. Business-day rollover is a minimal federal-observed helper, not a PA closure calendar.",
            "receipt_presumption_note": "Medicare receipt is presumed 5 days after notice unless rebutted by evidence (used only when anchor is receipt_presumed_5d)."
        },
        "safety": ["No PII. Verify against the actual notice and current rules.", "If mail receipt is disputed/rebutted, use actual receipt evidence.", "Business-day rollover uses a minimal US federal observed-holiday set; verify local/PA filing rules and closures."],
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--program", required=True)
    ap.add_argument("--event", required=True)
    ap.add_argument("--notice-date", required=True, help="Anchor date (YYYY-MM-DD). For receipt-presumed rules, pass notice date.")
    ap.add_argument("--anchor", default=None, help="Override anchor (e.g. notice_date, receipt_presumed_5d, termination_date, coverage_end_date, final_adverse_determination_date)")
    ap.add_argument("--roll-forward", choices=["none","business_day"], default="none", help="Optionally roll due date forward to next business day (US federal observed holidays + optional PA closure dataset)")
    ap.add_argument("--closures-file", default="", help="Optional JSON closure dataset (pa_state_closures_*.json) for PA/state closure roll-forward")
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
        out = compute(args.program, args.event, d, args.anchor, args.roll_forward, args.closures_file or None)
    except KeyError as e:
        print(json.dumps({"ok": False, "error": str(e), "supported": [f"{k[0]}/{k[1]}" for k in RULES]})); return 2
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
