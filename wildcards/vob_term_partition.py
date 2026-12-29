"""Partition VoB terms into verified vs unverified (fail-closed)."""
from __future__ import annotations
from typing import Any, Dict, List


def partition_vob_terms(terms: List[Dict[str, Any]]) -> Dict[str, Any]:
    verified: List[Dict[str, Any]] = []
    unverified: List[Dict[str, Any]] = []
    issues: List[Dict[str, Any]] = []
    for i, t in enumerate(terms or []):
        if not isinstance(t, dict):
            issues.append({"code":"INVALID_TERM","index":i}); continue
        status = str(t.get("status") or "")
        amt = t.get("amount_cents")
        if not isinstance(amt, int) or isinstance(amt, bool):
            issues.append({"code":"INVALID_AMOUNT_CENTS","index":i}); continue
        if status == "VERIFIED":
            if not str(t.get("citation") or "").strip():
                issues.append({"code":"MISSING_CITATION","index":i, "term_id": t.get("term_id")})
            verified.append(t)
        elif status == "UNVERIFIED_CONTRACT_TERM":
            unverified.append(t)
        else:
            issues.append({"code":"UNSUPPORTED_STATUS","index":i,"status":status})
    return {"ok": len(issues) == 0, "verified": verified, "unverified": unverified, "issues": issues}
