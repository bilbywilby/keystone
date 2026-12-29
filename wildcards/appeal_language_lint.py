"""#W7: Appeal/dispute language safety lint with citation/plain-language hints."""
from __future__ import annotations

from typing import Any, Dict, List

from .calm_mode import render_summary
from .citation_sheet import build_citation
from .wc09_gatekeeper import lint_report_text


def lint_appeal_text(text: str, rule_ids: List[str] | None = None, cohort_size: int = 5) -> Dict[str, Any]:
    gate = lint_report_text(text, cohort_size=cohort_size, min_k=5)
    citations = [build_citation({"rule_id": rid}) for rid in (rule_ids or [])]
    missing_citations = [c["rule_id"] for c in citations if c.get("metadata_status") == "missing_metadata"]
    readability = {
        "too_long": len(text) > 4000,
        "all_caps": text.isupper() and len(text) > 40,
        "has_dates": any(ch.isdigit() for ch in text),
    }
    warnings: List[str] = []
    if not gate.get("passed"):
        warnings.append("gatekeeper_failed")
    if missing_citations:
        warnings.append("missing_citation_metadata")
    if readability["too_long"]:
        warnings.append("text_too_long")
    plain = render_summary({"plain_summary": "Review the flagged wording and attach source citations before sending.", "legal_detail": "Use neutral factual language and cite rule IDs."}, {"plain_language": True, "show_legal_detail": False})
    return {
        "schema_version": "1.0",
        "ok": len(warnings) == 0,
        "gate": gate,
        "citations": citations,
        "missing_citations": missing_citations,
        "readability": readability,
        "warnings": warnings,
        "safe_rewrite_hint": plain["text"],
    }
