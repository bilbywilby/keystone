"""#M3-9: Deadline copilot tasks and urgency states."""
from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional


def _parse_iso(value: object) -> Optional[date]:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return date.fromisoformat(value.strip())
    except ValueError:
        return None


def build_tasks(claim_id_hash: str, as_of: str, anchors: Dict[str, str]) -> Dict[str, Any]:
    """Build deadline tasks from known anchors.

    anchors may include: sol_due, appeal_due, eca_wait_until, external_review_due.
    Dates are ISO YYYY-MM-DD. Unknown anchors are omitted (never guessed).
    """
    today = _parse_iso(as_of)
    if today is None:
        raise ValueError("as_of must be ISO date")
    templates = {
        "sol_due": ("Check limitations deadline", "high", "PA_SOL_4Y", "A-1"),
        "appeal_due": ("File appeal", "high", "APPEAL_DEADLINE", "A-2"),
        "eca_wait_until": ("501(r) ECA pause window ends", "medium", "501R_ECA", "C-1"),
        "external_review_due": ("Request external review / IDR", "high", "NSA_OON_EMERGENCY", "B-1"),
    }
    tasks: List[Dict[str, Any]] = []
    unknown: List[str] = []
    for key, (label, priority, rule_id, template_id) in templates.items():
        raw = anchors.get(key)
        if not raw:
            continue
        due = _parse_iso(raw)
        if due is None:
            unknown.append(key)
            continue
        days = (due - today).days
        if days < 0:
            status = "overdue"
        elif days <= 30:
            status = "due_soon"
        else:
            status = "on_track"
        tasks.append({
            "id": f"{claim_id_hash}:{key}",
            "label": label,
            "due_date": due.isoformat(),
            "days_remaining": days,
            "priority": priority,
            "status": status,
            "rule_id": rule_id,
            "template_id": template_id,
            "done": False,
        })
    tasks.sort(key=lambda t: (t["days_remaining"], 0 if t["priority"] == "high" else 1, t["label"]))
    overall = "unknown"
    if tasks:
        if any(t["status"] == "overdue" for t in tasks):
            overall = "overdue"
        elif any(t["status"] == "due_soon" for t in tasks):
            overall = "due_soon"
        else:
            overall = "on_track"
    return {
        "schema_version": "1.0",
        "claim_id_hash": claim_id_hash,
        "as_of": today.isoformat(),
        "overall_status": overall,
        "tasks": tasks,
        "unknown_anchors": unknown,
    }
