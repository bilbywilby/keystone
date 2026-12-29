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


_DEFAULT_TEMPLATES = {
    "sol_due": ("Check limitations deadline", "high", "PA_SOL_4Y", "A-1"),
    "appeal_due": ("File appeal", "high", "APPEAL_DEADLINE", "A-2"),
    "eca_wait_until": ("501(r) ECA pause window ends", "medium", "501R_ECA", "C-1"),
    "external_review_due": ("Request external review / IDR", "high", "NSA_OON_EMERGENCY", "B-1"),
}


def build_tasks(claim_id_hash: str, as_of: str, anchors: Dict[str, str], urgent_days: int = 30) -> Dict[str, Any]:
    """Build deadline tasks from known anchors.

    anchors may include: sol_due, appeal_due, eca_wait_until, external_review_due.
    Dates are ISO YYYY-MM-DD. Unknown/invalid anchors are reported, never guessed.
    """
    today = _parse_iso(as_of)
    if today is None:
        raise ValueError("as_of must be ISO date")
    if not isinstance(urgent_days, int) or urgent_days < 0:
        raise ValueError("urgent_days must be >= 0")
    if not isinstance(anchors, dict):
        raise ValueError("anchors must be a dict")

    tasks: List[Dict[str, Any]] = []
    unknown: List[str] = []
    for key, (label, priority, rule_id, template_id) in _DEFAULT_TEMPLATES.items():
        raw = anchors.get(key)
        if raw is None or (isinstance(raw, str) and not raw.strip()):
            continue
        due = _parse_iso(raw)
        if due is None:
            unknown.append(key)
            continue
        days = (due - today).days
        if days < 0:
            status = "overdue"
        elif days <= urgent_days:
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

    # Custom anchors: caller provides label/rule/template prefixed as custom_*
    for key in sorted(k for k in anchors.keys() if str(k).startswith("custom_")):
        raw = anchors.get(key)
        due = _parse_iso(raw)
        if due is None:
            unknown.append(str(key))
            continue
        days = (due - today).days
        status = "overdue" if days < 0 else ("due_soon" if days <= urgent_days else "on_track")
        tasks.append({
            "id": f"{claim_id_hash}:{key}",
            "label": str(key).replace("custom_", "", 1).replace("_", " ").strip().title() or "Custom deadline",
            "due_date": due.isoformat(),
            "days_remaining": days,
            "priority": "medium",
            "status": status,
            "rule_id": "CUSTOM",
            "template_id": "",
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
    elif unknown:
        overall = "unknown"

    return {
        "schema_version": "1.1",
        "claim_id_hash": str(claim_id_hash or "UNKNOWN"),
        "as_of": today.isoformat(),
        "urgent_days": urgent_days,
        "overall_status": overall,
        "tasks": tasks,
        "unknown_anchors": sorted(set(unknown)),
        "task_count": len(tasks),
    }
