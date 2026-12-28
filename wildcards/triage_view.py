"""#9: Accessibility-first 'one next deadline' triage card model."""
from typing import Dict, List

def next_deadline_card(actions: List[Dict[str, object]], font_scale: float = 1.0) -> Dict[str, object]:
    if not actions:
        return {"headline": "No active deadlines detected.", "talkback_label": "No active deadlines detected", "font_scale": font_scale}
    top = sorted(actions, key=lambda a: str(a.get("due_date") or "9999-12-31"))[0]
    headline = f"{top['title']} — due {top['due_date']}"
    return {
        "headline": headline,
        "citation": top["citation"],
        "talkback_label": f"Next deadline: {top['title']}, due {top['due_date']}, citing {top['citation']}",
        "font_scale": max(1.0, min(font_scale, 3.0)),
    }
