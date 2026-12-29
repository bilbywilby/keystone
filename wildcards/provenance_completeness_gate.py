"""Fail-closed gate for provenance/term completeness (stdlib-only)."""
from __future__ import annotations

from typing import Any, Dict, List

from .contract_term_provenance import normalize_provenance


def check_provenance_completeness(entries: List[Dict[str, Any]], *, require_provenance: bool = True, require_reason_key: bool = True) -> Dict[str, Any]:
    issues: List[Dict[str, Any]] = []
    for i, entry in enumerate(entries or []):
        if not isinstance(entry, dict):
            issues.append({"code":"INVALID_ENTRY","index":i}); continue
        code = entry.get("code")
        if code == "UNVERIFIED_CONTRACT_TERM":
            if require_reason_key and not str(entry.get("reason_key") or "").strip():
                issues.append({"code":"MISSING_REASON_KEY","index":i,"field":entry.get("field")})
            prov = entry.get("provenance")
            if require_provenance:
                if not isinstance(prov, dict) or not prov:
                    issues.append({"code":"MISSING_PROVENANCE","index":i,"field":entry.get("field")})
                else:
                    try:
                        # accepts canonical or alias keys
                        normalize_provenance(prov, term_key=str(entry.get("term_key") or entry.get("field") or ""))
                    except Exception as e:
                        issues.append({"code":"INVALID_PROVENANCE","index":i,"field":entry.get("field"),"message":str(e)})
            if not str(entry.get("field") or "").strip():
                issues.append({"code":"MISSING_FIELD","index":i})
    return {"ok": len(issues) == 0, "issue_count": len(issues), "issues": issues, "checked": len(entries or [])}
