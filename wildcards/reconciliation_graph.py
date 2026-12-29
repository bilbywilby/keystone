"""#2 Adversarial EOB/claim reconciliation graph (stdlib-only)."""
from __future__ import annotations
from typing import Any, Dict, List


def build_reconciliation_graph(lines: List[Dict[str, Any]]) -> Dict[str, Any]:
    nodes=[]; edges=[]; issues=[]
    totals={"billed_cents":0,"allowed_cents":0,"paid_cents":0,"patient_cents":0}
    for i,line in enumerate(lines or []):
        lid = str(line.get("line_id") or f"line_{i+1}")
        billed=int(line.get("billed_cents",0)); allowed=int(line.get("allowed_cents",0)); paid=int(line.get("paid_cents",0)); patient=int(line.get("patient_cents", max(billed-paid,0)))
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
