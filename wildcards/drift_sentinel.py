"""#8: Effective-date and sunset checker for statutory/rate rule packs."""
from datetime import date
from typing import Dict

def evaluate_rule_pack(schema_version: str, effective_date: str, sunset_date: str, as_of: date) -> Dict[str, object]:
    eff = date.fromisoformat(effective_date)
    sun = date.fromisoformat(sunset_date) if sunset_date else None
    if sun is not None and sun < eff:
        raise ValueError(f"sunset_date {sunset_date!r} precedes effective_date {effective_date!r}")
    if as_of < eff:
        status, confidence = "not_yet_effective", "low"
    elif sun and as_of > sun:
        status, confidence = "expired", "degraded"
    else:
        status, confidence = "active", "verified"
    return {
        "schema_version": schema_version,
        "status": status,
        "confidence": confidence,
        "as_of": as_of.isoformat(),
    }
