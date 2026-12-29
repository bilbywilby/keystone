"""#2: Retroactive rule-pack lookup keyed by service_date (stdlib-only)."""
from __future__ import annotations

from datetime import date
from typing import Any, List, Optional


def _parse_date(value: Any) -> date:
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        raise ValueError(f"expected ISO date string, got {type(value)!r}")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"invalid ISO date: {value!r}") from exc


def covering_pack(service_date: date, packs: List[dict]) -> Optional[dict]:
    """Return the rule pack whose [effective_date, sunset_date) covers service_date.

    Raises ValueError if more than one pack covers the date (ambiguous).
    """
    if not isinstance(service_date, date):
        raise ValueError(f"service_date must be a date, got {type(service_date)!r}")
    matches: List[dict] = []
    for p in packs:
        if not isinstance(p, dict) or "effective_date" not in p:
            raise ValueError(f"rule pack missing effective_date: {p!r}")
        eff = _parse_date(p["effective_date"])
        sun_raw = p.get("sunset_date")
        if eff > service_date:
            continue
        if sun_raw is not None and service_date >= _parse_date(sun_raw):
            continue
        matches.append(p)
    if len(matches) > 1:
        raise ValueError(f"overlapping rule packs cover service_date {service_date.isoformat()}")
    return matches[0] if matches else None


def temporal_blind(service_date: date, packs: List[dict]) -> bool:
    """True when no rule pack covers service_date."""
    return covering_pack(service_date, packs) is None
