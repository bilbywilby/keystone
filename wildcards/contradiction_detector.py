"""#2 Contradiction detector over claim/EOB line fields (stdlib-only)."""
from __future__ import annotations

from typing import Any, Dict, List


def detect_contradictions(lines: List[Dict[str, Any]]) -> Dict[str, Any]:
    issues: List[Dict[str, Any]] = []
    for i, line in enumerate(lines or []):
        if not isinstance(line, dict):
            issues.append({"code":"INVALID_LINE","line_index":i})
            continue
        lid = str(line.get("line_id") or f"line_{i+1}")
        billed = int(line.get("billed_cents", 0))
        allowed = int(line.get("allowed_cents", 0))
        paid = int(line.get("paid_cents", 0))
        patient = int(line.get("patient_cents", 0))
        service_date = line.get("service_date")
        eob_date = line.get("eob_date")
        cpt = line.get("cpt")
        eob_cpt = line.get("eob_cpt")
        modifier = line.get("modifier")
        eob_modifier = line.get("eob_modifier")
        pos = line.get("pos")
        eob_pos = line.get("eob_pos")
        if cpt and eob_cpt and str(cpt) != str(eob_cpt):
            issues.append({"code":"CPT_MISMATCH","line_id":lid,"claim":cpt,"eob":eob_cpt})
        if modifier and eob_modifier and str(modifier) != str(eob_modifier):
            issues.append({"code":"MODIFIER_MISMATCH","line_id":lid,"claim":modifier,"eob":eob_modifier})
        if pos and eob_pos and str(pos) != str(eob_pos):
            issues.append({"code":"POS_MISMATCH","line_id":lid,"claim":pos,"eob":eob_pos})
        if service_date and eob_date and str(eob_date) < str(service_date):
            issues.append({"code":"EOB_BEFORE_SERVICE","line_id":lid,"service_date":service_date,"eob_date":eob_date})
        if allowed > billed:
            issues.append({"code":"ALLOWED_EXCEEDS_BILLED","line_id":lid})
        if paid > allowed and allowed >= 0:
            issues.append({"code":"PAID_EXCEEDS_ALLOWED","line_id":lid})
        if billed - paid - patient != 0:
            issues.append({"code":"CONSERVATION_MISMATCH","line_id":lid,"delta_cents":billed-paid-patient})
    return {"ok": len(issues) == 0, "issue_count": len(issues), "issues": issues}
