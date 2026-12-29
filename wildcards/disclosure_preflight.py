"""Preflight gate for disclosure-safe outputs (PII/k-anonymity/phrasing)."""
from __future__ import annotations

import re
from typing import Any, Dict, List

from .wc09_gatekeeper import lint_report_text

_EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE = re.compile(r"\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b")
_SSN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_DOB = re.compile(r"\b(?:DOB|Date of Birth)\s*[:=]?\s*\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b", re.I)


def scan_pii(text: str) -> List[Dict[str, str]]:
    hits: List[Dict[str, str]] = []
    for name, pat in (("email", _EMAIL), ("phone", _PHONE), ("ssn", _SSN), ("dob", _DOB)):
        if pat.search(text or ""):
            hits.append({"code": "PII_DETECTED", "kind": name})
    return hits


def preflight_disclosure(text: str, *, cohort_size: int | None = None, min_k: int = 5, strict_k: int = 11) -> Dict[str, Any]:
    issues: List[Dict[str, Any]] = []
    pii = scan_pii(text)
    issues.extend(pii)
    gate = lint_report_text(text or "", cohort_size=cohort_size if cohort_size is not None else max(min_k, 0), min_k=min_k)
    if not gate.get("passed", False):
        issues.append({"code": "DISCLOSURE_GATE_FAILED", "detail": gate})
    k_ok = cohort_size is None or int(cohort_size) >= int(min_k)
    k_strict_ok = cohort_size is None or int(cohort_size) >= int(strict_k)
    if cohort_size is not None and not k_ok:
        issues.append({"code": "K_ANONYMITY_BELOW_MIN", "cohort_size": int(cohort_size), "min_k": int(min_k)})
    return {
        "ok": len(issues) == 0,
        "issues": issues,
        "k_ok": k_ok,
        "k_strict_ok": k_strict_ok,
        "gate": gate,
    }
