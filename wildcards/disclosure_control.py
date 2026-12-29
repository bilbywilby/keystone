"""Cohort & disclosure-control telemetry guard (stdlib-only).

Enforces minimum cell sizes (k-anonymity) and flags risky language in exports.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Mapping, Sequence

__all__ = ["suppress_small_cells", "lint_legal_language"]


DEFAMATORY_TERMS = ["fraud", "scam", "criminal", "fake", "lie", "liar", "crook"]


def suppress_small_cells(rows: List[Mapping[str, Any]], *, count_key: str = "count", k: int = 11) -> Dict[str, Any]:
    if k < 1:
        raise ValueError("k must be >= 1")
    suppressed = 0
    kept: List[Dict[str, Any]] = []
    for row in rows:
        c = row.get(count_key)
        if isinstance(c, int) and not isinstance(c, bool) and c < k:
            suppressed += 1
            kept.append({**{k2: v2 for k2, v2 in row.items()}, count_key: "<k", "suppressed": True})
        else:
            kept.append({**{k2: v2 for k2, v2 in row.items()}, "suppressed": False})
    return {"ok": True, "k": k, "suppressed_rows": suppressed, "rows": kept}


def lint_legal_language(text: str) -> Dict[str, Any]:
    """Flag potentially defamatory/absolute language for human review."""
    if not isinstance(text, str):
        raise ValueError("text must be str")
    lower = text.lower()
    findings = []
    for term in DEFAMATORY_TERMS:
        if re.search(rf"\b{re.escape(term)}\b", lower):
            findings.append({"term": term, "severity": "ERROR", "message": "Potentially defamatory/absolute term; use neutral factual language."})
    return {"ok": len(findings) == 0, "findings": findings}
