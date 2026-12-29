from __future__ import annotations

import unicodedata

_BIDI_CHARS = frozenset({"\u202a", "\u202b", "\u202c", "\u202d", "\u202e", "\u2066", "\u2067", "\u2068", "\u2069"})


def quarantine_ocr_span(text: str, dpi: int = 300, rotation_deg: int = 0) -> dict[str, object]:
    reasons: list[str] = []
    if any(ch in _BIDI_CHARS for ch in text):
        reasons.append("bidi_control_detected")
    normalized = unicodedata.normalize('NFKC', text)
    if normalized != text:
        reasons.append("unicode_compatibility_fold")
    if dpi < 200:
        reasons.append("low_dpi")
    if rotation_deg % 360 not in (0, 180):
        reasons.append("skewed_rotation")
    return {
        "quarantined": bool(reasons),
        "reasons": reasons,
        "sanitized_text": "".join(ch for ch in normalized if ch not in _BIDI_CHARS),
    }
