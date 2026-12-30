"""Flag common facility-fee / misc-charge anomalies (informational, stdlib-only)."""
from __future__ import annotations
from typing import Any, Dict, List

def detect_facility_fee_anomalies(lines: List[Dict[str,Any]]) -> Dict[str,Any]:
    issues=[]
    seen={}
    for i,line in enumerate(lines or []):
        lid=str((line or {}).get("line_id") or f"line_{i+1}")
        code=str((line or {}).get("code") or "").upper()
        desc=str((line or {}).get("description") or "").lower()
        rev=str((line or {}).get("revenue_code") or "")
        dos=str((line or {}).get("date_of_service") or "")
        amt=(line or {}).get("billed_cents",0)
        if isinstance(amt,bool) or not isinstance(amt,int): amt=0
        key=(code,dos,amt)
        if code and dos and key in seen:
            issues.append({"code":"DUPLICATE_CHARGE_SUSPECT","line_id":lid,"other_line_id":seen[key]})
        elif code and dos:
            seen[key]=lid
        if not code and ("misc" in desc or "supply" in desc or "facility" in desc):
            issues.append({"code":"UNITEMIZED_MISC_CHARGE","line_id":lid,"description":(line or {}).get("description")})
        if "facility fee" in desc or rev.startswith("045") or rev.startswith("098"):
            issues.append({"code":"FACILITY_FEE_REVIEW","line_id":lid,"revenue_code":rev,"severity":"WARN"})
    return {"ok":len([i for i in issues if i.get("severity")!="WARN"])==0,"issue_count":len(issues),"issues":issues,"disclaimer":"Informational only; request itemized/coded support for flagged charges."}
