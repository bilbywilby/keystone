"""Split-bill / ghost-provider reconciliation (stdlib-only).

Groups separate ancillary invoices sharing date-of-service/facility against a
convening facility GFE to surface unquoted ancillary charges.
"""
from __future__ import annotations

from typing import Any, Dict, List


def reconcile_split_bills(
    *,
    gfe_lines: List[Dict[str, Any]],
    invoices: List[Dict[str, Any]],
) -> Dict[str, Any]:
    # index GFE by (dos, facility_npi, code)
    gfe_index = {}
    for ln in gfe_lines:
        key = (
            str(ln.get("dos") or ln.get("service_date") or "").strip(),
            str(ln.get("facility_npi") or ln.get("npi") or "").strip(),
            str(ln.get("code") or ln.get("cpt") or "").strip().upper(),
        )
        gfe_index.setdefault(key, 0)
        gfe_index[key] += int(ln.get("cents") or ln.get("estimated_cents") or 0)

    findings = []
    unquoted_total = 0
    quoted_total = 0
    for inv in invoices:
        dos = str(inv.get("dos") or inv.get("service_date") or "").strip()
        facility = str(inv.get("facility_npi") or inv.get("npi") or "").strip()
        provider_type = str(inv.get("provider_type") or "unknown").strip().lower()
        lines = list(inv.get("lines") or [])
        for ln in lines:
            code = str(ln.get("code") or ln.get("cpt") or "").strip().upper()
            cents = int(ln.get("cents") or ln.get("charged_cents") or 0)
            key = (dos, facility, code)
            quoted = key in gfe_index
            if quoted:
                quoted_total += cents
            else:
                unquoted_total += cents
            findings.append({
                "dos": dos,
                "facility_npi": facility,
                "provider_type": provider_type,
                "code": code,
                "cents": cents,
                "quoted_in_gfe": quoted,
                "reason_code": None if quoted else "UNQUOTED_ANCILLARY_CHARGE",
            })

    findings.sort(key=lambda r: (0 if not r["quoted_in_gfe"] else 1, r["dos"], r["facility_npi"], r["provider_type"], r["code"]))
    unquoted_count = sum(1 for f in findings if not f["quoted_in_gfe"])
    next_steps = []
    if unquoted_count:
        next_steps.append("Request itemized bills and the convening-provider/facility GFE for the same date of service; dispute unquoted ancillary charges in writing.")
    else:
        next_steps.append("No unquoted lines detected against the provided GFE; keep GFE/invoices for records.")
    return {
        "engine": "split_bill_reconciler",
        "invoice_count": len(invoices),
        "line_count": len(findings),
        "unquoted_line_count": unquoted_count,
        "unquoted_total_cents": unquoted_total,
        "quoted_total_cents": quoted_total,
        "findings": findings,
        "next_steps": next_steps,
        "disclaimer": "Informational only. Verify convening provider/facility GFE obligations and service grouping before dispute.",
    }
