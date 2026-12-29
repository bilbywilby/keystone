"""#10 Accessibility-first plain-language reading mode (stdlib-only)."""
from __future__ import annotations
from typing import Any, Dict, List


def build_reading_mode(text: str, *, lang: str = "en", max_line_chars: int = 72) -> Dict[str, Any]:
    if lang not in ("en","es"):
        raise ValueError("unsupported lang")
    # simple deterministic chunking for large-text readability
    words = (text or "").split()
    lines=[]; cur=[]; n=0
    for w in words:
        if n + len(w) + (1 if cur else 0) > max_line_chars and cur:
            lines.append(" ".join(cur)); cur=[w]; n=len(w)
        else:
            cur.append(w); n = n + len(w) + (1 if len(cur)>1 else 0)
    if cur: lines.append(" ".join(cur))
    summary = lines[0] if lines else ""
    return {
        "schema_version":"1.0",
        "lang": lang,
        "summary": summary,
        "lines": lines,
        "line_count": len(lines),
        "char_count": len(text or ""),
        "accessibility": {"high_contrast_recommended": True, "talkback_friendly": True, "max_line_chars": max_line_chars},
    }
