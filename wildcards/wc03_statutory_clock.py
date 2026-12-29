from __future__ import annotations

from datetime import date, timedelta


def evaluate_clocks(
    service_date: date,
    as_of: date,
    toll_days: int = 0,
    appeal_window_days: int = 180,
    pa_sol_years: int = 4,
) -> dict[str, object]:
    if toll_days < 0:
        raise ValueError("toll_days must be non-negative")
    appeal_due = service_date + timedelta(days=appeal_window_days + toll_days)
    sol_due = date(service_date.year + pa_sol_years, service_date.month, service_date.day) + timedelta(days=toll_days)
    return {
        "appeal_due": appeal_due.isoformat(),
        "appeal_days_remaining": (appeal_due - as_of).days,
        "pa_sol_due": sol_due.isoformat(),
        "pa_sol_expired": as_of > sol_due,
        "statute_anchor": "42 Pa.C.S. § 5525(a) / 45 CFR Part 149",
    }
