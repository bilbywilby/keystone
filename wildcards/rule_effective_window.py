"""Deterministic effective-date rule window checker (stdlib-only)."""
from __future__ import annotations
from datetime import date
from typing import Any, Dict


def check_effective_window(*, as_of: str, effective_start: str, effective_end: str | None = None, rule_id: str = "", citation: str = "") -> Dict[str, Any]:
    d_as = date.fromisoformat(str(as_of))
    d_start = date.fromisoformat(str(effective_start))
    d_end = date.fromisoformat(str(effective_end)) if effective_end else None
    in_window = d_as >= d_start and (d_end is None or d_as <= d_end)
    status = "IN_WINDOW" if in_window else ("BEFORE_EFFECTIVE" if d_as < d_start else "AFTER_EFFECTIVE_END")
    return {
        "ok": in_window,
        "status": status,
        "rule_id": rule_id,
        "citation": citation,
        "as_of": d_as.isoformat(),
        "effective_start": d_start.isoformat(),
        "effective_end": d_end.isoformat() if d_end else None,
        "ambiguous": False,
    }
