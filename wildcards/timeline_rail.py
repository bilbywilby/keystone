"""#M3-1: Build a deterministic forensic timeline rail from claim events."""
from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional


_EVENT_ORDER = {
    "service": 10,
    "bill_issued": 20,
    "eob": 30,
    "denial": 40,
    "appeal_filed": 50,
    "appeal_decision": 60,
    "collection_notice": 70,
    "payment": 80,
}


def _parse_iso(value: object) -> Optional[date]:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return date.fromisoformat(value.strip())
    except ValueError:
        return None


def _event(claim_id: str, event_type: str, when: str, source: str, confidence: str = "stated") -> Dict[str, Any]:
    return {
        "claim_id": claim_id,
        "type": event_type,
        "date": when,
        "source": source,
        "confidence": confidence,
    }


def build_timeline(claim: Dict[str, Any]) -> Dict[str, Any]:
    """Return sorted timeline events and missing-date warnings for a claim.

    Expected claim keys (all optional): claim_id, service_date, bill_issued_date,
    eob_date, denial_date, appeal_filed_date, appeal_decision_date, collection_notice_date.
    Unknown/missing dates are reported, not guessed.
    """
    claim_id = str(claim.get("claim_id") or "UNKNOWN")
    mapping = [
        ("service_date", "service", "claim.service_date"),
        ("bill_issued_date", "bill_issued", "claim.bill_issued_date"),
        ("eob_date", "eob", "claim.eob_date"),
        ("denial_date", "denial", "claim.denial_date"),
        ("appeal_filed_date", "appeal_filed", "claim.appeal_filed_date"),
        ("appeal_decision_date", "appeal_decision", "claim.appeal_decision_date"),
        ("collection_notice_date", "collection_notice", "claim.collection_notice_date"),
    ]
    events: List[Dict[str, Any]] = []
    missing: List[str] = []
    invalid: List[str] = []
    for field, event_type, source in mapping:
        raw = claim.get(field)
        if raw is None or (isinstance(raw, str) and not raw.strip()):
            missing.append(field)
            continue
        parsed = _parse_iso(raw)
        if parsed is None:
            invalid.append(field)
            continue
        events.append(_event(claim_id, event_type, parsed.isoformat(), source))

    events.sort(key=lambda e: (_parse_iso(e["date"]) or date.min, _EVENT_ORDER.get(e["type"], 999), e["type"]))
    return {
        "schema_version": "1.0",
        "claim_id": claim_id,
        "events": events,
        "missing_fields": missing,
        "invalid_fields": invalid,
        "status": "ok" if events else "empty",
    }


def deadline_status(due_date: str, as_of: str, urgent_days: int = 30) -> Dict[str, Any]:
    """Classify a deadline relative to as_of (deterministic, no clock access)."""
    due = _parse_iso(due_date)
    today = _parse_iso(as_of)
    if due is None or today is None:
        return {"status": "unknown", "days_remaining": None, "due_date": due_date, "as_of": as_of}
    days = (due - today).days
    if days < 0:
        status = "time_barred"
    elif days <= urgent_days:
        status = "urgent"
    else:
        status = "on_track"
    return {"status": status, "days_remaining": days, "due_date": due.isoformat(), "as_of": today.isoformat()}
