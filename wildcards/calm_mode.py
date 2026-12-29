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


def normalize_prefs(prefs: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """Normalize accessibility prefs with safe defaults (local-only state)."""
    src = prefs or {}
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
    plain = str(summary.get("plain_summary") or summary.get("summary") or "").strip()
    legal = str(summary.get("legal_detail") or "").strip()
    text = plain or legal or "No summary available."
    if p["show_legal_detail"] and legal and legal != text:
        text = f"{text}\n\nLegal detail: {legal}"
    return {
        "schema_version": "1.0",
        "text": text,
        "plain_language": p["plain_language"],
        "high_contrast": p["high_contrast"],
        "text_scale": p["text_scale"],
        "reduce_motion": p["reduce_motion"],
        "show_legal_detail": p["show_legal_detail"],
        "dynamic_color": p["dynamic_color"],
    }
