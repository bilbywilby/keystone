"""Bilingual calm-recovery dispute timeline synthesizer (stdlib-only).

Synthesizes ledger events into plain-language EN/ES milestones with next-action dates.
No legal determinations; outputs are review prompts.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, Dict, List, Optional

__all__ = ["synthesize_timeline", "format_timeline_text"]


EVENT_LABELS = {
    "claim_received": {"en": "Claim received", "es": "Reclamación recibida"},
    "eob_received": {"en": "EOB received", "es": "EOB recibido"},
    "appeal_mailed": {"en": "Appeal mailed", "es": "Apelación enviada"},
    "response_deadline": {"en": "Response deadline", "es": "Fecha límite de respuesta"},
    "idr_filed": {"en": "IDR filed", "es": "IDR presentado"},
}


def _label(kind: str, lang: str) -> str:
    entry = EVENT_LABELS.get(kind, {"en": kind.replace("_", " ").title(), "es": kind.replace("_", " ").title()})
    return entry.get(lang, entry["en"])


def synthesize_timeline(events: List[Dict[str, Any]], *, lang: str = "en", today: Optional[str] = None) -> Dict[str, Any]:
    if lang not in ("en", "es"):
        raise ValueError("lang must be 'en' or 'es'")
    today_d = date.fromisoformat(today) if today else None
    milestones = []
    for e in events:
        if not isinstance(e, dict):
            continue
        kind = str(e.get("kind") or "event")
        d = e.get("date")
        milestone = {
            "kind": kind,
            "label": _label(kind, lang),
            "date": d,
            "status": "recorded",
        }
        if today_d and isinstance(d, str):
            try:
                dd = date.fromisoformat(d)
                if dd < today_d:
                    milestone["status"] = "past"
                elif dd == today_d:
                    milestone["status"] = "today"
                else:
                    milestone["status"] = "upcoming"
                    milestone["days_until"] = (dd - today_d).days
            except Exception:
                milestone["status"] = "unknown_date"
        milestones.append(milestone)
    # sort by date when possible
    milestones.sort(key=lambda m: (m.get("date") is None, m.get("date") or ""))
    next_action = None
    for m in milestones:
        if m.get("status") in ("today", "upcoming"):
            next_action = m
            break
    return {"schema_version": "1.0", "lang": lang, "today": today, "milestones": milestones, "next_action": next_action}


def format_timeline_text(timeline: Dict[str, Any]) -> str:
    lang = timeline.get("lang", "en")
    header = "Timeline" if lang == "en" else "Cronología"
    lines = [f"# {header}"]
    for m in timeline.get("milestones", []):
        when = m.get("date") or "?"
        lines.append(f"- {when}: {m.get('label')} ({m.get('status')})")
    nxt = timeline.get("next_action")
    if nxt:
        label = "Next action" if lang == "en" else "Próxima acción"
        lines.append(f"\n{label}: {nxt.get('label')} on {nxt.get('date')}")
    return "\n".join(lines) + "\n"
