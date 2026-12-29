from __future__ import annotations

_FORBIDDEN_PHRASES = ("fraudulent scheme", "criminal enterprise", "defamatory")


def lint_report_text(text: str, cohort_size: int, min_k: int = 5) -> dict[str, object]:
    lowered = text.lower()
    legal_hits = [p for p in _FORBIDDEN_PHRASES if p in lowered]
    disclosure_violation = cohort_size < min_k
    return {
        "passed": not legal_hits and not disclosure_violation,
        "legal_hits": legal_hits,
        "disclosure_violation": disclosure_violation,
    }
