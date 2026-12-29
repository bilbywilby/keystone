"""#M3-10: Calm Audit Mode accessibility/plain-language preferences model."""
from __future__ import annotations

from typing import Any, Dict


DEFAULT_PREFS: Dict[str, Any] = {
    "plain_language": True,
    "high_contrast": False,
    "text_scale": 1.0,
    "reduce_motion": False,
    "show_legal_detail": False,
    "dynamic_color": True,
}

# Color-independent status labels for M3 UI (pair with icon + text, never color alone).
STATUS_LABELS: Dict[str, Dict[str, str]] = {
    "on_track": {"label": "On track", "icon": "check_circle"},
    "due_soon": {"label": "Due soon", "icon": "schedule"},
    "urgent": {"label": "Urgent", "icon": "warning"},
    "overdue": {"label": "Overdue", "icon": "error"},
    "time_barred": {"label": "Time-barred", "icon": "block"},
    "unknown": {"label": "Needs date", "icon": "help"},
    "verified": {"label": "Verified", "icon": "verified"},
    "mismatch": {"label": "Mismatch", "icon": "error"},
    "missing": {"label": "Missing", "icon": "report"},
}


def normalize_prefs(prefs: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """Normalize accessibility prefs with safe defaults (local-only state)."""
    src = prefs or {}
    if not isinstance(src, dict):
        src = {}
    out = dict(DEFAULT_PREFS)
    for key in ("plain_language", "high_contrast", "reduce_motion", "show_legal_detail", "dynamic_color"):
        if key in src:
            out[key] = bool(src[key])
    if "text_scale" in src:
        try:
            scale = float(src["text_scale"])
        except (TypeError, ValueError):
            scale = 1.0
        if scale < 0.85:
            scale = 0.85
        if scale > 2.0:
            scale = 2.0
        out["text_scale"] = round(scale, 2)
    return out


def render_summary(summary: Dict[str, Any], prefs: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """Return a UI-ready summary block honoring calm/plain-language prefs."""
    p = normalize_prefs(prefs)
    if not isinstance(summary, dict):
        summary = {}
    plain = str(summary.get("plain_summary") or summary.get("summary") or "").strip()
    legal = str(summary.get("legal_detail") or "").strip()
    text = plain or legal or "No summary available."
    if p["show_legal_detail"] and legal and legal != text:
        text = f"{text}\n\nLegal detail: {legal}"
    if not p["plain_language"] and legal:
        text = legal
        if p["show_legal_detail"] and plain and plain != legal:
            text = f"{legal}\n\nPlain summary: {plain}"
    return {
        "schema_version": "1.1",
        "text": text,
        "plain_language": p["plain_language"],
        "high_contrast": p["high_contrast"],
        "text_scale": p["text_scale"],
        "reduce_motion": p["reduce_motion"],
        "show_legal_detail": p["show_legal_detail"],
        "dynamic_color": p["dynamic_color"],
    }


def status_label(status: object) -> Dict[str, str]:
    """Return a color-independent label/icon for a status token."""
    key = str(status or "unknown").strip().lower()
    return dict(STATUS_LABELS.get(key, STATUS_LABELS["unknown"]))
