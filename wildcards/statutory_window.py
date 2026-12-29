"""Deterministic statutory effective-date/SOL window (stdlib-only)."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Dict, Optional


@dataclass(frozen=True)
class StatuteWindow:
    statute_id: str
    effective_from: str
    effective_to: Optional[str]
    sol_days: int

    def is_active_on(self, dos: str) -> bool:
        d = date.fromisoformat(dos)
        start = date.fromisoformat(self.effective_from)
        if d < start:
            return False
        if self.effective_to:
            end = date.fromisoformat(self.effective_to)
            if d > end:
                return False
        return True

    def deadline_from(self, anchor: str) -> str:
        a = date.fromisoformat(anchor)
        return (a + timedelta(days=int(self.sol_days))).isoformat()


def evaluate_statutory_window(*, statute_id: str, effective_from: str, effective_to: str | None, sol_days: int, date_of_service: str, anchor_date: str | None = None) -> Dict[str, Any]:
    w = StatuteWindow(statute_id=str(statute_id), effective_from=str(effective_from), effective_to=str(effective_to) if effective_to else None, sol_days=int(sol_days))
    active = w.is_active_on(date_of_service)
    out: Dict[str, Any] = {
        "ok": True,
        "statute_id": w.statute_id,
        "effective_from": w.effective_from,
        "effective_to": w.effective_to,
        "sol_days": w.sol_days,
        "date_of_service": date.fromisoformat(date_of_service).isoformat(),
        "active_on_date_of_service": active,
    }
    if anchor_date:
        out["anchor_date"] = date.fromisoformat(anchor_date).isoformat()
        out["deadline_date"] = w.deadline_from(anchor_date)
    return out
