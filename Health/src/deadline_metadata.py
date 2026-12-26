"""Deadline metadata calculator (stdlib-only, fail-closed, no legal advice).

Purpose:
  Compute day-count metadata from provided dates and known window days.
  Does NOT give legal advice and does NOT guess missing dates.

Outputs are metadata only: "days_remaining", "days_elapsed", "status".
"""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date
from typing import Any


class DeadlineInputError(ValueError):
    pass


def _parse_iso_date(v: Any, field: str) -> date:
    if not isinstance(v, str) or len(v) != 10:
        raise DeadlineInputError(f"{field} must be YYYY-MM-DD")
    try:
        y, m, d = v.split('-')
        return date(int(y), int(m), int(d))
    except Exception as exc:
        raise DeadlineInputError(f"{field} invalid date") from exc


def compute_deadline_metadata(*, reference_date: str | None, event_date: str | None, window_days: int | None, label: str) -> dict[str, Any]:
    if not isinstance(label, str) or not label.strip():
        raise DeadlineInputError("label required")
    if window_days is not None and (not isinstance(window_days, int) or isinstance(window_days, bool) or window_days < 0):
        raise DeadlineInputError("window_days must be non-negative int or None")
    if event_date is None or reference_date is None or window_days is None:
        return {
            "label": label,
            "status": "UNKNOWN_DATE_OR_WINDOW",
            "event_date": event_date,
            "reference_date": reference_date,
            "window_days": window_days,
            "days_elapsed": None,
            "days_remaining": None,
            "legal_advice": False,
        }
    ev = _parse_iso_date(event_date, "event_date")
    ref = _parse_iso_date(reference_date, "reference_date")
    elapsed = (ref - ev).days
    remaining = window_days - elapsed
    status = "WITHIN_WINDOW" if remaining >= 0 else "WINDOW_EXPIRED"
    return {
        "label": label,
        "status": status,
        "event_date": event_date,
        "reference_date": reference_date,
        "window_days": window_days,
        "days_elapsed": elapsed,
        "days_remaining": remaining,
        "legal_advice": False,
    }
