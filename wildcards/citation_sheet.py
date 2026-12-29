"""#M3-4: Map an audit flag to an explainable citation sheet card."""
from __future__ import annotations

from typing import Any, Dict, List


_DEFAULT_CITATIONS: Dict[str, Dict[str, Any]] = {
    "PA_SOL_4Y": {
        "statute": "Pennsylvania contract limitations period",
        "title": "PA 4-year written-contract limitations period",
        "plain_summary": "This claim may be outside Pennsylvania's 4-year written-contract time limit, depending on accrual date.",
        "source_ref": "42 Pa.C.S. § 5525(a)(8) (verify current text)",
        "template_id": "A-1",
        "next_steps": ["Confirm accrual date and last payment/activity.", "Preserve denial/EOB and timeline records."],
        "evidence_needed": ["Service date", "Bill/notice date", "Payment/activity dates"],
    },
    "NSA_OON_EMERGENCY": {
        "statute": "No Surprises Act",
        "title": "Out-of-network emergency cost-sharing protection",
        "plain_summary": "Emergency out-of-network cost sharing may be limited to in-network levels under NSA rules.",
        "source_ref": "45 C.F.R. Part 149 (verify applicable provision)",
        "template_id": "B-1",
        "next_steps": ["Compare in-network vs out-of-network cost sharing.", "Request itemized bill and EOB."],
        "evidence_needed": ["EOB", "Itemized bill", "Network status/notice"],
    },
    "501R_ECA": {
        "statute": "26 U.S.C. § 501(r)",
        "title": "501(r) extraordinary collection action protections",
        "plain_summary": "A 501(r) hospital may need to meet financial-assistance/notice steps before certain collection actions.",
        "source_ref": "26 U.S.C. § 501(r); 26 C.F.R. § 1.501(r)-6 (verify)",
        "template_id": "C-1",
        "next_steps": ["Check financial assistance policy/notice timing.", "Pause and request written policy if missing."],
        "evidence_needed": ["Hospital bills/notices", "FAP application/notice", "Collection notices"],
    },
    "FDCPA_FCEUA": {
        "statute": "FDCPA / PA FCEUA",
        "title": "Debt collection conduct and validation protections",
        "plain_summary": "Collection conduct may fall under FDCPA (third-party collector) and/or PA FCEUA (creditor/collector). Track matters.",
        "source_ref": "15 U.S.C. § 1692 et seq.; 73 P.S. § 2270.1 et seq. (verify)",
        "template_id": "D-1",
        "next_steps": ["Request debt validation in writing.", "Keep call/letter log and copies."],
        "evidence_needed": ["Collection letters", "Call log", "Validation request/response"],
    },
    "CO-96": {
        "statute": "Plan/coverage denial",
        "title": "Non-covered / denial code review",
        "plain_summary": "The denial reason should be specific and supported by plan terms and EOB details.",
        "source_ref": "EOB/plan documents; applicable appeal rules (verify)",
        "template_id": "A-2",
        "next_steps": ["Request denial rationale and plan citation.", "Check appeal deadline on notice."],
        "evidence_needed": ["EOB", "Denial letter", "Plan/SBC terms"],
    },
    "CO-16": {
        "statute": "Claim information / denial",
        "title": "Missing or incomplete information denial",
        "plain_summary": "The claim may have been denied for missing information. Ask what specific item is missing and resubmit/appeal as appropriate.",
        "source_ref": "EOB/denial notice; plan appeal rules (verify)",
        "template_id": "A-2",
        "next_steps": ["Request exact missing information list.", "Resubmit with proof of delivery."],
        "evidence_needed": ["EOB/denial", "Submitted claim", "Resubmission proof"],
    },
}


def _as_str_list(value: object) -> List[str]:
    if not isinstance(value, list):
        return []
    return [str(v).strip() for v in value if str(v).strip()]


def build_citation(flag: Dict[str, Any], rules_version: str = "unknown") -> Dict[str, Any]:
    """Build a UI citation card for a finding/flag. Safe fallback when unknown."""
    if not isinstance(flag, dict):
        flag = {}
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

    next_steps = _as_str_list(flag.get("next_steps")) or list(base.get("next_steps") or [])
    evidence_needed = _as_str_list(flag.get("evidence_needed")) or list(base.get("evidence_needed") or [])
    return {
        "schema_version": "1.1",
        "rule_id": rule_id,
        "statute": str(flag.get("statute") or base.get("statute") or "UNKNOWN"),
        "title": str(flag.get("title") or base.get("title") or "Flag requires review"),
        "plain_summary": str(flag.get("plain_summary") or base.get("plain_summary") or "This item was flagged. Review evidence and source records before action."),
        "evidence_paths": evidence_paths,
        "source_ref": str(flag.get("source_ref") or base.get("source_ref") or "Source metadata unavailable"),
        "template_id": str(flag.get("template_id") or base.get("template_id") or ""),
        "next_steps": next_steps,
        "evidence_needed": evidence_needed,
        "version": str(rules_version or "unknown"),
        "metadata_status": "ok" if base or flag.get("source_ref") else "missing_metadata",
    }
