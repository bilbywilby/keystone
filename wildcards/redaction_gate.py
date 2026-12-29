"""Offline redaction/quarantine gate (stdlib-only).

Fail-closed check for residual PII-like patterns before export.
Not OCR; pattern-based safety net for extracted text.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List

__all__ = ["scan_for_residual_pii", "gate_export_text", "gate_layout_blocks"]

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


def gate_layout_blocks(blocks: list[dict[str, Any]], *, min_confidence: float = 0.85) -> Dict[str, Any]:
    """Fail-closed gate for OCR/layout-extracted blocks.

    Each block: {"text": str, "confidence": float (0..1), "bbox": [x,y,w,h] (optional)}
    Blocks with missing/low confidence or residual PII are quarantined.
    """
    if not isinstance(blocks, list):
        raise ValueError("blocks must be a list")
    if not (0.0 <= min_confidence <= 1.0):
        raise ValueError("min_confidence must be within 0..1")
    reasons: List[str] = []
    findings: List[Dict[str, Any]] = []
    sanitized: List[Dict[str, Any]] = []
    for i, b in enumerate(blocks):
        if not isinstance(b, dict):
            reasons.append("INVALID_BLOCK")
            findings.append({"index": i, "type": "INVALID_BLOCK"})
            continue
        text = b.get("text", "")
        conf = b.get("confidence", 0.0)
        if not isinstance(text, str):
            reasons.append("INVALID_BLOCK_TEXT")
            findings.append({"index": i, "type": "INVALID_BLOCK_TEXT"})
            continue
        if not isinstance(conf, (int, float)) or isinstance(conf, bool) or not (0.0 <= float(conf) <= 1.0):
            reasons.append("INVALID_CONFIDENCE")
            findings.append({"index": i, "type": "INVALID_CONFIDENCE"})
            conf = 0.0
        conf = float(conf)
        bbox = b.get("bbox")
        if bbox is not None:
            if not (isinstance(bbox, list) and len(bbox) == 4 and all(isinstance(n, (int, float)) and not isinstance(n, bool) for n in bbox)):
                reasons.append("INVALID_BBOX")
                findings.append({"index": i, "type": "INVALID_BBOX"})
        if conf < min_confidence:
            reasons.append("LOW_CONFIDENCE")
            findings.append({"index": i, "type": "LOW_CONFIDENCE", "confidence": conf})
        pii = scan_for_residual_pii(text)
        for p in pii:
            reasons.append("RESIDUAL_PII")
            findings.append({"index": i, **p})
        sanitized.append({"index": i, "text": text, "confidence": conf, "bbox": bbox, "pii": pii})
    # de-dupe reasons
    seen=set(); uniq=[]
    for r in reasons:
        if r not in seen: seen.add(r); uniq.append(r)
    status = "QUARANTINE" if uniq else "OK"
    return {"status": status, "ok": status == "OK", "reasons": uniq, "findings": findings, "blocks": sanitized}
