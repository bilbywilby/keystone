"""Time-anchored statutory deadline engine (stdlib-only).

Computes hard statutory clocks from exact filing/denial/service dates.
Deterministic, integer-day math. No network.

Clocks included (informational; verify applicability):
- FDCPA debt-validation window: 30 days from first collection notice (15 U.S.C. § 1692g; 12 C.F.R. § 1006.34)
- No Surprises Act open negotiation: 30 business-days window starting within 4 business days? (we model the 30-calendar-day open negotiation period + 4-day IDR initiation window as explicit anchors; caller supplies anchor)
- No Surprises Act IDR initiation: 4 business days after open-negotiation period ends (45 C.F.R. § 149.510) — modeled as calendar-day helper with explicit anchor dates; caller should supply actual dates.
- PA contract limitations: 4 years (42 Pa.C.S. § 5525(a))
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional


def _d(v: Any, field: str) -> date:
    if isinstance(v, date):
        return v
    if isinstance(v, str) and v.strip():
        return date.fromisoformat(v.strip())
    raise ValueError(f"{field} must be ISO date")


def _clock(name: str, anchor: date, due: date, as_of: date, citation: str, *, status_note: str = "") -> Dict[str, Any]:
    days_remaining = (due - as_of).days
    return {
        "name": name,
        "anchor_date": anchor.isoformat(),
        "due_date": due.isoformat(),
        "as_of": as_of.isoformat(),
        "days_remaining": days_remaining,
        "expired": days_remaining < 0,
        "due_today": days_remaining == 0,
        "citation": citation,
        "status_note": status_note,
    }


def compute_deadlines(
    *,
    as_of: str | date,
    first_collection_notice_date: str | date | None = None,
    denial_date: str | date | None = None,
    open_negotiation_start_date: str | date | None = None,
    open_negotiation_end_date: str | date | None = None,
    service_date: str | date | None = None,
    toll_days: int = 0,
) -> Dict[str, Any]:
    if toll_days < 0:
        raise ValueError("toll_days must be non-negative")
    as_of_d = _d(as_of, "as_of")
    clocks: List[Dict[str, Any]] = []
    toll = timedelta(days=toll_days)

    if first_collection_notice_date:
        anchor = _d(first_collection_notice_date, "first_collection_notice_date")
        due = anchor + timedelta(days=30) + toll
        clocks.append(_clock(
            "fdcpa_validation_window",
            anchor, due, as_of_d,
            "15 U.S.C. § 1692g; 12 C.F.R. § 1006.34 (Reg F)",
            status_note="30-day debt validation/dispute window from first collection notice (verify notice date).",
        ))

    if open_negotiation_start_date:
        anchor = _d(open_negotiation_start_date, "open_negotiation_start_date")
        due = anchor + timedelta(days=30) + toll
        clocks.append(_clock(
            "nsa_open_negotiation",
            anchor, due, as_of_d,
            "45 C.F.R. § 149.510(b) (No Surprises Act open negotiation period)",
            status_note="30-business-day period modeled as 30 calendar days; verify business-day count.",
        ))

    if open_negotiation_end_date:
        anchor = _d(open_negotiation_end_date, "open_negotiation_end_date")
        due = anchor + timedelta(days=4) + toll
        clocks.append(_clock(
            "nsa_idr_initiation",
            anchor, due, as_of_d,
            "45 C.F.R. § 149.510(c) (No Surprises Act IDR initiation window)",
            status_note="4-business-day initiation window modeled as 4 calendar days; verify business-day count.",
        ))

    if denial_date:
        anchor = _d(denial_date, "denial_date")
        due = anchor + timedelta(days=180) + toll
        clocks.append(_clock(
            "erisa_appeal_180d",
            anchor, due, as_of_d,
            "29 C.F.R. § 2560.503-1 (ERISA claims procedure; plan-specific)",
            status_note="180-day appeal window common for ERISA plans; verify plan terms.",
        ))

    if service_date:
        anchor = _d(service_date, "service_date")
        sol_due = date(anchor.year + 4, anchor.month, anchor.day) + toll
        clocks.append(_clock(
            "pa_contract_sol_4y",
            anchor, sol_due, as_of_d,
            "42 Pa.C.S. § 5525(a)",
            status_note="PA written-contract limitations period (4 years); verify accrual/tolling.",
        ))

    clocks_sorted = sorted(clocks, key=lambda c: (c["due_date"], c["name"]))
    next_due = None
    for c in clocks_sorted:
        if not c["expired"]:
            next_due = c
            break
    return {
        "as_of": as_of_d.isoformat(),
        "clock_count": len(clocks_sorted),
        "expired_count": len([c for c in clocks_sorted if c["expired"]]),
        "next_due": next_due,
        "clocks": clocks_sorted,
        "disclaimer": "Informational only, not legal advice. Verify dates, notice method, business-day rules, tolling, and plan terms before acting.",
    }


def deadlines_from_ledger(*, ledger_path: str | Path, as_of: str | date) -> Dict[str, Any]:
    """Read JSONL ledger and compute deadlines from the latest relevant event dates."""
    path = Path(ledger_path)
    if not path.exists():
        raise FileNotFoundError(str(path))
    dates: Dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except Exception:
            continue
        if not isinstance(obj, dict):
            continue
        event = str(obj.get("event") or obj.get("type") or "")
        # pick up common date-bearing fields
        for key in ("first_collection_notice_date", "denial_date", "open_negotiation_start_date", "open_negotiation_end_date", "service_date"):
            if obj.get(key):
                dates[key] = str(obj[key])
        # event-based inference
        if event in {"collection_notice", "first_collection_notice"} and obj.get("date"):
            dates["first_collection_notice_date"] = str(obj["date"])
        if event in {"denial", "claim_denied"} and obj.get("date"):
            dates["denial_date"] = str(obj["date"])
        if event in {"service", "date_of_service"} and obj.get("date"):
            dates["service_date"] = str(obj["date"])
    result = compute_deadlines(as_of=as_of, **{k: v for k, v in dates.items() if k in {"first_collection_notice_date","denial_date","open_negotiation_start_date","open_negotiation_end_date","service_date"}})
    result["source_ledger"] = str(path)
    result["extracted_dates"] = dates
    return result
