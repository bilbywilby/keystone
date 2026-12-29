"""#2 Adversarial EOB/claim reconciliation graph (stdlib-only)."""
from __future__ import annotations
from typing import Any, Dict, List


def _as_cents(v: Any, field: str) -> int:
    if isinstance(v, bool) or not isinstance(v, int):
        raise TypeError(f"{field} must be int cents")
    return v


def build_reconciliation_graph(lines: List[Dict[str, Any]]) -> Dict[str, Any]:
    nodes=[]; edges=[]; issues=[]
    totals={"billed_cents":0,"allowed_cents":0,"paid_cents":0,"patient_cents":0}
    for i,line in enumerate(lines or []):
        if not isinstance(line, dict):
            issues.append({"code":"INVALID_LINE","line_index":i})
            continue
        lid = str(line.get("line_id") or f"line_{i+1}")
        billed=_as_cents(line.get("billed_cents",0), "billed_cents"); allowed=_as_cents(line.get("allowed_cents",0), "allowed_cents"); paid=_as_cents(line.get("paid_cents",0), "paid_cents")
        patient_raw = line.get("patient_cents", billed-paid)
        patient=_as_cents(patient_raw, "patient_cents")
        totals["billed_cents"]+=billed; totals["allowed_cents"]+=allowed; totals["paid_cents"]+=paid; totals["patient_cents"]+=patient
        nodes.append({"id":lid,"type":"claim_line","billed_cents":billed,"allowed_cents":allowed,"paid_cents":paid,"patient_cents":patient})
        if paid + patient - billed > 0 and allowed < 0:
            issues.append({"code":"NEGATIVE_ALLOWED","line_id":lid})
        if allowed > billed:
            issues.append({"code":"ALLOWED_EXCEEDS_BILLED","line_id":lid})
        if paid > allowed and allowed >= 0:
            issues.append({"code":"PAID_EXCEEDS_ALLOWED","line_id":lid})
        if billed - paid - patient != 0:
            issues.append({"code":"CONSERVATION_MISMATCH","line_id":lid,"delta_cents":billed-paid-patient})
            edges.append({"from":lid,"to":"unattributed_adjustment","delta_cents":billed-paid-patient})
    return {"nodes":nodes,"edges":edges,"issues":issues,"totals":totals,"ok":len(issues)==0}
