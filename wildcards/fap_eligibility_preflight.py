"""Evidence-only charity care / financial assistance preflight (informational)."""
from __future__ import annotations
from typing import Any, Dict

def check_fap_preflight(*, is_nonprofit:bool|None=None, fap_policy_seen:bool=False, fap_application_submitted:bool=False, income_docs_ready:bool=False, bill_in_collections:bool=False, financial_assistance_screened:bool=False) -> Dict[str,Any]:
    issues=[]; next_steps=[]
    if is_nonprofit is None:
        issues.append({"code":"UNKNOWN_NONPROFIT_STATUS"})
        next_steps.append("Confirm whether the facility is nonprofit and whether a financial assistance policy (FAP) applies.")
    if is_nonprofit is True and not fap_policy_seen:
        issues.append({"code":"FAP_POLICY_NOT_VERIFIED"})
        next_steps.append("Request the facility's financial assistance policy and application (FAP/plain-language summary).")
    if is_nonprofit is True and not financial_assistance_screened:
        issues.append({"code":"FAP_SCREENING_NOT_CONFIRMED"})
        next_steps.append("Ask for a financial assistance screening before paying/negotiating the full amount.")
    if is_nonprofit is True and fap_policy_seen and not fap_application_submitted and not income_docs_ready:
        next_steps.append("If eligible, gather income/household documents and submit the FAP application; keep copies/proof.")
    if bill_in_collections:
        issues.append({"code":"COLLECTIONS_RISK_REVIEW"})
        next_steps.append("If collections/credit reporting is threatened, request written debt validation and keep a dispute/hold timeline (informational).")
    return {"ok":len(issues)==0,"is_nonprofit":is_nonprofit,"issues":issues,"next_steps":next_steps,"disclaimer":"Informational only, not legal/financial advice. Verify eligibility with the provider and applicable rules."}
