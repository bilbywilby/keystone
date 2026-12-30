"""Fail-closed itemized-bill completeness gate (stdlib-only)."""
from __future__ import annotations
from typing import Any, Dict, List

REQUIRED = ["line_id","code","billed_cents","units","date_of_service"]

def check_itemized_bill_completeness(*, lines: List[Dict[str,Any]], claim_id:str="", provider_name:str="", provider_npi:str="") -> Dict[str,Any]:
    issues=[]
    if not str(claim_id).strip(): issues.append({"code":"MISSING_CLAIM_ID"})
    if not str(provider_name).strip() and not str(provider_npi).strip(): issues.append({"code":"MISSING_PROVIDER_ID"})
    for i,line in enumerate(lines or []):
        if not isinstance(line,dict): issues.append({"code":"INVALID_LINE","index":i}); continue
        for f in REQUIRED:
            if line.get(f) in (None,""): issues.append({"code":"MISSING_FIELD","line_id":line.get("line_id",f"line_{i+1}"),"field":f})
        bc=line.get("billed_cents")
        if bc is not None and (isinstance(bc,bool) or not isinstance(bc,int) or bc < 0): issues.append({"code":"INVALID_CENTS","line_id":line.get("line_id",f"line_{i+1}")})
    return {"ok": len(issues)==0, "issue_count":len(issues), "issues":issues, "next_step": "compile_dispute" if not issues else "request_itemized_bill_or_fix_fields", "disclaimer":"Informational only; request a complete itemized bill before disputing."}
