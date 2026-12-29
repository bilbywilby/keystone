"""Offline redaction/quarantine gate (stdlib-only).

Fail-closed check for residual PII-like patterns before export.
Not OCR; pattern-based safety net for extracted text.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List

__all__ = ["scan_for_residual_pii", "gate_export_text"]

PATTERNS = {
    "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "phone": re.compile(r"\b(?:\+1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}\b"),
    "email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    "mrn_like": re.compile(r"\b(?:MRN|Member ID|MemberID|Policy #|Policy No\.?)\s*[:#]?\s*[A-Z0-9-]{5,}\b", re.I),
}


def scan_for_residual_pii(text: str) -> List[Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    if not isinstance(text, str):
        raise ValueError("text must be str")
    for name, pat in PATTERNS.items():
        m = pat.search(text)
        if m:
            findings.append({"type": name, "match_preview": m.group(0)[:4] + "***"})
    return findings


def gate_export_text(text: str, *, min_confidence: float = 1.0, confidence: float = 1.0) -> Dict[str, Any]:
    """Return QUARANTINE/OK decision. Low confidence fails closed."""
    if not (0.0 <= confidence <= 1.0) or not (0.0 <= min_confidence <= 1.0):
        raise ValueError("confidence values must be within 0..1")
    findings = scan_for_residual_pii(text)
    reasons = []
    if confidence < min_confidence:
        reasons.append("LOW_CONFIDENCE")
    if findings:
        reasons.append("RESIDUAL_PII")
    status = "QUARANTINE" if reasons else "OK"
    return {"status": status, "ok": status == "OK", "reasons": reasons, "findings": findings, "confidence": confidence}
