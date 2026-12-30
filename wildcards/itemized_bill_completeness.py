"""Fail-closed itemized-bill completeness gate (stdlib-only)."""
from __future__ import annotations
from typing import Any, Dict, List

REQUIRED = ["line_id","code","billed_cents","units","date_of_service"]

def _luhn_check_digit(number: str) -> int:
    digits = [int(c) for c in number]
    parity = (len(digits) + 1) % 2
    total = 0
    for i, d in enumerate(digits):
        if i % 2 == parity:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return (10 - (total % 10)) % 10


def _valid_npi(npi: str) -> bool:
    n = str(npi).strip()
    if len(n) != 10 or not n.isdigit():
        return False
    # CMS NPI Luhn: prefix 80840 + first 9 digits, check digit must match 10th.
    expected = _luhn_check_digit("80840" + n[:9])
    return int(n[9]) == expected


def check_itemized_bill_completeness(*, lines: List[Dict[str,Any]], claim_id:str="", provider_name:str="", provider_npi:str="") -> Dict[str,Any]:
    issues=[]
    if not str(claim_id).strip(): issues.append({"code":"MISSING_CLAIM_ID"})
    npi_raw = str(provider_npi).strip()
    name_raw = str(provider_name).strip()
    if npi_raw and not _valid_npi(npi_raw):
        issues.append({"code":"INVALID_PROVIDER_NPI","field":"provider_npi"})
    if not name_raw and not _valid_npi(npi_raw):
        issues.append({"code":"MISSING_PROVIDER_ID"})
    for i,line in enumerate(lines or []):
        if not isinstance(line,dict): issues.append({"code":"INVALID_LINE","index":i}); continue
        for f in REQUIRED:
            if line.get(f) in (None,""): issues.append({"code":"MISSING_FIELD","line_id":line.get("line_id",f"line_{i+1}"),"field":f})
        bc=line.get("billed_cents")
        if bc is not None and (isinstance(bc,bool) or not isinstance(bc,int) or bc < 0): issues.append({"code":"INVALID_CENTS","line_id":line.get("line_id",f"line_{i+1}")})
    return {"ok": len(issues)==0, "issue_count":len(issues), "issues":issues, "next_step": "compile_dispute" if not issues else "request_itemized_bill_or_fix_fields", "disclaimer":"Informational only; request a complete itemized bill before disputing."}
