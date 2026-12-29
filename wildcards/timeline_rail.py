"""#M3-1: Build a deterministic forensic timeline rail from claim events."""
from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional


_EVENT_ORDER = {
    "service": 10,
    "service_end": 15,
    "bill_issued": 20,
    "eob": 30,
    "denial": 40,
    "appeal_filed": 50,
    "appeal_decision": 60,
    "collection_notice": 70,
    "payment": 80,
    "void": 90,
}

_FIELD_MAP = [
    ("service_date", "service", "claim.service_date"),
    ("service_end_date", "service_end", "claim.service_end_date"),
    ("bill_issued_date", "bill_issued", "claim.bill_issued_date"),
    ("eob_date", "eob", "claim.eob_date"),
    ("denial_date", "denial", "claim.denial_date"),
    ("appeal_filed_date", "appeal_filed", "claim.appeal_filed_date"),
    ("appeal_decision_date", "appeal_decision", "claim.appeal_decision_date"),
    ("collection_notice_date", "collection_notice", "claim.collection_notice_date"),
    ("paid_date", "payment", "claim.paid_date"),
    ("void_date", "void", "claim.void_date"),
]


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
    """Return sorted timeline events and missing/invalid date warnings.

    Unknown/missing dates are reported, never guessed. Extra caller-supplied
    events can be passed via claim["events"] as list[{type,date,source,confidence}].
    """
    if not isinstance(claim, dict):
        raise ValueError("claim must be a dict")
    claim_id = str(claim.get("claim_id") or "UNKNOWN")
    events: List[Dict[str, Any]] = []
    missing: List[str] = []
    invalid: List[str] = []
    for field, event_type, source in _FIELD_MAP:
        raw = claim.get(field)
        if raw is None or (isinstance(raw, str) and not raw.strip()):
            missing.append(field)
            continue
        parsed = _parse_iso(raw)
        if parsed is None:
            invalid.append(field)
            continue
        events.append(_event(claim_id, event_type, parsed.isoformat(), source))

    for extra in (claim.get("events") or []):
        if not isinstance(extra, dict):
            invalid.append("events[]")
            continue
        etype = str(extra.get("type") or "").strip() or "note"
        raw = extra.get("date")
        parsed = _parse_iso(raw)
        if parsed is None:
            invalid.append(f"events:{etype}")
            continue
        events.append(_event(
            claim_id,
            etype,
            parsed.isoformat(),
            str(extra.get("source") or "claim.events"),
            str(extra.get("confidence") or "stated"),
        ))

    events.sort(key=lambda e: (_parse_iso(e["date"]) or date.min, _EVENT_ORDER.get(e["type"], 999), e["type"], e["source"]))
    return {
        "schema_version": "1.1",
        "claim_id": claim_id,
        "events": events,
        "event_count": len(events),
        "missing_fields": missing,
        "invalid_fields": invalid,
        "status": "ok" if events else "empty",
    }


def deadline_status(due_date: str, as_of: str, urgent_days: int = 30) -> Dict[str, Any]:
    """Classify a deadline relative to as_of (deterministic, no clock access)."""
    if not isinstance(urgent_days, int) or urgent_days < 0:
        raise ValueError("urgent_days must be a non-negative int")
    due = _parse_iso(due_date)
    today = _parse_iso(as_of)
    if due is None or today is None:
        return {"status": "unknown", "days_remaining": None, "due_date": due_date, "as_of": as_of, "urgent_days": urgent_days}
    days = (due - today).days
    if days < 0:
        status = "time_barred"
    elif days <= urgent_days:
        status = "urgent"
    else:
        status = "on_track"
    return {"status": status, "days_remaining": days, "due_date": due.isoformat(), "as_of": today.isoformat(), "urgent_days": urgent_days}


def build_timeline_with_deadlines(claim: Dict[str, Any], as_of: str, deadlines: Optional[Dict[str, str]] = None, urgent_days: int = 30) -> Dict[str, Any]:
    """Convenience: timeline plus evaluated deadline statuses for UI rail."""
    base = build_timeline(claim)
    evaluated = []
    for label, due in sorted((deadlines or {}).items()):
        item = deadline_status(due, as_of, urgent_days=urgent_days)
        item["label"] = label
        evaluated.append(item)
    overall = "unknown"
    if evaluated:
        statuses = {d["status"] for d in evaluated}
        if "time_barred" in statuses:
            overall = "time_barred"
        elif "urgent" in statuses:
            overall = "urgent"
        elif "unknown" in statuses:
            overall = "unknown"
        else:
            overall = "on_track"
    base["as_of"] = as_of
    base["deadlines"] = evaluated
    base["deadline_overall"] = overall
    return base
