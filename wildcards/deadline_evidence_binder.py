"""#W4: Bind deadlines to required evidence and flag missing-proof risk."""
from __future__ import annotations

from typing import Any, Dict, List

from .deadline_copilot import build_tasks


_REQUIRED = {
    "appeal_due": ["denial_letter", "eob", "appeal_draft"],
    "sol_due": ["bill", "contract_or_account_record"],
    "external_review_due": ["denial_letter", "eob", "appeal_decision"],
    "eca_wait_until": ["fap_notice", "billing_statement"],
}


def bind_deadlines(claim_id_hash: str, as_of: str, anchors: Dict[str, str], evidence_present: List[str] | None = None, urgent_days: int = 30) -> Dict[str, Any]:
    tasks = build_tasks(claim_id_hash, as_of, anchors, urgent_days=urgent_days)
    present = set(str(x).strip() for x in (evidence_present or []) if str(x).strip())
    bindings = []
    missing_proof_risk = 0
    for t in tasks.get("tasks", []):
        # map task id suffix back to key
        key = str(t.get("id", "")).split(":", 1)[-1]
        required = list(_REQUIRED.get(key, ["supporting_document"]))
        missing = [r for r in required if r not in present]
        risk = bool(missing and t.get("status") in ("due_soon", "overdue"))
        if risk:
            missing_proof_risk += 1
        bindings.append({
            "task_id": t.get("id"),
            "label": t.get("label"),
            "status": t.get("status"),
            "required_evidence": required,
            "missing_evidence": missing,
            "deadline_at_risk_due_to_missing_proof": risk,
        })
    return {
        "schema_version": "1.0",
        "claim_id_hash": claim_id_hash,
        "as_of": tasks.get("as_of"),
        "overall_status": tasks.get("overall_status"),
        "missing_proof_risk_count": missing_proof_risk,
        "bindings": bindings,
    }
