"""#M3-4: Map an audit flag to an explainable citation sheet card."""
from __future__ import annotations

from typing import Any, Dict, List, Optional


_DEFAULT_CITATIONS: Dict[str, Dict[str, str]] = {
    "PA_SOL_4Y": {
        "statute": "Pennsylvania contract limitations period",
        "title": "PA 4-year written-contract limitations period",
        "plain_summary": "This claim may be outside Pennsylvania's 4-year written-contract time limit, depending on accrual date.",
        "source_ref": "42 Pa.C.S. § 5525(a)(8) (verify current text)",
        "template_id": "A-1",
    },
    "NSA_OON_EMERGENCY": {
        "statute": "No Surprises Act",
        "title": "Out-of-network emergency cost-sharing protection",
        "plain_summary": "Emergency out-of-network cost sharing may be limited to in-network levels under NSA rules.",
        "source_ref": "45 C.F.R. Part 149 (verify applicable provision)",
        "template_id": "B-1",
    },
    "501R_ECA": {
        "statute": "26 U.S.C. § 501(r)",
        "title": "501(r) extraordinary collection action protections",
        "plain_summary": "A 501(r) hospital may need to meet financial-assistance/notice steps before certain collection actions.",
        "source_ref": "26 U.S.C. § 501(r); 26 C.F.R. § 1.501(r)-6 (verify)",
        "template_id": "C-1",
    },
    "FDCPA_FCEUA": {
        "statute": "FDCPA / PA FCEUA",
        "title": "Debt collection conduct and validation protections",
        "plain_summary": "Collection conduct may fall under FDCPA (third-party collector) and/or PA FCEUA (creditor/collector). Track matters.",
        "source_ref": "15 U.S.C. § 1692 et seq.; 73 P.S. § 2270.1 et seq. (verify)",
        "template_id": "D-1",
    },
    "CO-96": {
        "statute": "Plan/coverage denial",
        "title": "Non-covered / denial code review",
        "plain_summary": "The denial reason should be specific and supported by plan terms and EOB details.",
        "source_ref": "EOB/plan documents; applicable appeal rules (verify)",
        "template_id": "A-2",
    },
}


def build_citation(flag: Dict[str, Any], rules_version: str = "unknown") -> Dict[str, Any]:
    """Build a UI citation card for a finding/flag. Safe fallback when unknown."""
    rule_id = str(flag.get("rule_id") or flag.get("id") or "UNKNOWN")
    base = dict(_DEFAULT_CITATIONS.get(rule_id, {}))
    evidence = flag.get("evidence")
    evidence_paths: List[str] = []
    if isinstance(evidence, list):
        for item in evidence:
            if isinstance(item, str):
                evidence_paths.append(item)
            elif isinstance(item, dict) and "path" in item:
                evidence_paths.append(str(item["path"]))
    return {
        "schema_version": "1.0",
        "rule_id": rule_id,
        "statute": str(flag.get("statute") or base.get("statute") or "UNKNOWN"),
        "title": str(flag.get("title") or base.get("title") or "Flag requires review"),
        "plain_summary": str(flag.get("plain_summary") or base.get("plain_summary") or "This item was flagged. Review evidence and source records before action."),
        "evidence_paths": evidence_paths,
        "source_ref": str(flag.get("source_ref") or base.get("source_ref") or "Source metadata unavailable"),
        "template_id": str(flag.get("template_id") or base.get("template_id") or ""),
        "version": rules_version,
        "metadata_status": "ok" if base or flag.get("source_ref") else "missing_metadata",
    }
