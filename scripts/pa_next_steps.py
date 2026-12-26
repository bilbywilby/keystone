#!/usr/bin/env python3
"""Deterministic PA health coverage next-step planner (stdlib-only, no PII).

Purpose:
  Give plain-language next steps for common PA coverage events using local rules.
Use case:
  python3 scripts/pa_next_steps.py --event missed_renewal --program MEDICAID_MA --as-of 2026-12-26
"""

from __future__ import annotations

import argparse
import json
from datetime import date

EVENTS = {
    "missed_renewal": {
        "title": "Missed MA/CHIP renewal (pink envelope)",
        "steps": [
            "Submit renewal/verification now via COMPASS/myCOMPASS PA or DHS 1-866-550-4355.",
            "If MA/CHIP already closed for missed renewal, request reopening within 90 days of termination (42 CFR § 435.916) before filing a new app if eligible.",
            "If no longer eligible for MA/CHIP, use Pennie SEP within 60 days before/after coverage end date (pennie.com / 1-844-844-8040).",
            "If closure seems wrong, file DHS appeal within 30 days of notice date; request Aid Paid Pending before effective date."],
        "citations": ["42 CFR § 435.916", "55 Pa. Code § 275.3(b)", "55 Pa. Code § 275.4"],
    },
    "loss_of_coverage": {
        "title": "MA/CHIP coverage ending or ended",
        "steps": [
            "Confirm termination effective date on DHS notice (not mail date).",
            "Check 90-day MA reopening if closure was procedural/missed renewal.",
            "If ineligible for MA/CHIP, enroll through Pennie SEP within 60 days before/after coverage end date.",
            "If error, appeal within 30 days of notice date and request Aid Paid Pending before effective date."],
        "citations": ["42 CFR § 435.916", "55 Pa. Code § 275.3(b)"],
    },
    "denial_medical": {
        "title": "Medical service denied (MA/CHIP/Pennie/Medicare context)",
        "steps": [
            "Save denial notice, EOB, and envelope/date evidence; do not guess deadlines.",
            "MA/CHIP: use plan/MCO appeal then External Grievance Review via MCO/DHS (NOT PID commercial portal).",
            "Pennie/commercial: complete internal appeal, then PID external review within 4 months of final adverse determination (40 P.S. § 991.2164e; 45 CFR § 147.136).",
            "Original Medicare: appeal from receipt (presumed 5 days after notice unless rebutted)."],
        "citations": ["40 P.S. § 991.2164e", "45 CFR § 147.136", "42 CFR § 405.942"],
    },
    "work_req_notice": {
        "title": "PA MA work/community engagement notice (2027)",
        "steps": [
            "Confirm if you are exempt (caregiver of child <14, pregnancy/postpartum, disability, medical frailty/SUD, etc.).",
            "Track 80 hours/month if non-exempt expansion adult (19-64).",
            "Hold-harmless window: 2027-01-01 through 2027-06-30 (no adverse action for missed reporting in window); enforcement begins 2027-07-01.",
            "If adverse action proposed, appeal within 30 days of notice date and request Aid Paid Pending before effective date."],
        "citations": ["P.L. 119-21", "PA DHS Medicaid Toolkit"],
    },
}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--event", required=True, choices=sorted(EVENTS.keys()))
    ap.add_argument("--program", default="MEDICAID_MA", choices=["MEDICAID_MA", "CHIP", "PENNIE", "MEDICARE"])
    ap.add_argument("--as-of", default=date.today().isoformat())
    args = ap.parse_args(argv)
    # validate date
    date.fromisoformat(args.as_of)
    plan = dict(EVENTS[args.event])
    out = {
        "as_of": args.as_of,
        "program": args.program,
        "event": args.event,
        "title": plan["title"],
        "steps": plan["steps"],
        "citations": plan["citations"],
        "safety": ["No PII required.", "Verify current notice dates/deadlines before acting.", "This is not legal advice."],
    }
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
