"""#W6: OCR quarantine to audit handoff queue."""
from __future__ import annotations

from typing import Any, Dict, List

from .audit_dashboard import summarize_findings
from .pii_redaction_studio import build_redaction_report
from .wc04_ocr_quarantine import quarantine_ocr_span


def build_handoff_queue(items: List[Dict[str, Any]], salt: bytes) -> Dict[str, Any]:
    """Quarantine OCR spans, redact snippets, and produce review queue."""
    queue = []
    findings = []
    for idx, item in enumerate(items or []):
        text = str((item or {}).get("text") or "")
        q = quarantine_ocr_span(text, dpi=int((item or {}).get("dpi", 300)), rotation_deg=int((item or {}).get("rotation_deg", 0)))
        red = build_redaction_report({"snippet": q.get("sanitized_text", "")}, salt)
        snippet = ((red.get("redacted_record") or {}).get("snippet") or "")
        needs_review = bool(q.get("quarantined")) or int(red.get("fields_found") or 0) > 0
        row = {
            "id": str((item or {}).get("id") or f"ocr-{idx+1}"),
            "status": "needs_review" if needs_review else "ready_for_audit",
            "reasons": list(q.get("reasons") or []),
            "redacted_snippet": snippet,
            "pii_fields_found": int(red.get("fields_found") or 0),
        }
        queue.append(row)
        if needs_review:
            findings.append({"id": row["id"], "statute": "OCR_QUALITY", "severity": "medium" if q.get("quarantined") else "low", "summary": ",".join(row["reasons"]) or "pii_detected"})
    dashboard = summarize_findings(findings, claim_id_hash="ocr-queue")
    return {
        "schema_version": "1.0",
        "total": len(queue),
        "needs_review": sum(1 for r in queue if r["status"] == "needs_review"),
        "ready_for_audit": sum(1 for r in queue if r["status"] == "ready_for_audit"),
        "queue": queue,
        "dashboard": dashboard,
    }
