"""Deterministic statute/deadline window delta engine (stdlib date math only)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, Dict


@dataclass(frozen=True)
class WindowDelta:
    anchor_date: str
    as_of: str
    due_date: str
    days_remaining: int
    days_elapsed: int
    expired: bool
    status: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "anchor_date": self.anchor_date,
            "as_of": self.as_of,
            "due_date": self.due_date,
            "days_remaining": self.days_remaining,
            "days_elapsed": self.days_elapsed,
            "expired": self.expired,
            "status": self.status,
        }


def _parse_iso(value: str, field: str) -> date:
    try:
        return date.fromisoformat(str(value))
    except Exception as e:
        raise ValueError(f"invalid ISO date for {field}: {value!r}") from e


def compute_window(anchor_date: str, as_of: str, window_days: int, *, label: str = "window") -> Dict[str, Any]:
    if not isinstance(window_days, int):
        raise ValueError("window_days must be int")
    anchor = _parse_iso(anchor_date, "anchor_date")
    current = _parse_iso(as_of, "as_of")
    due = date.fromordinal(anchor.toordinal() + window_days)
    remaining = (due.toordinal() - current.toordinal())
    elapsed = (current.toordinal() - anchor.toordinal())
    expired = remaining < 0
    status = "expired" if expired else ("due_today" if remaining == 0 else "open")
    return {
        "label": label,
        "window_days": window_days,
        **WindowDelta(anchor.isoformat(), current.isoformat(), due.isoformat(), remaining, elapsed, expired, status).to_dict(),
    }
