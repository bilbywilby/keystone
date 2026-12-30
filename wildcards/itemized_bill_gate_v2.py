"""Fail-closed itemized-bill completeness gate for direct-pay disputes (stdlib-only)."""
from __future__ import annotations

from typing import Any, Dict, List

REQUIRED_FIELDS = ("code", "billed_cents", "date_of_service", "npi")


def _has(v: Any) -> bool:
    return v is not None and str(v).strip() != ""


def evaluate_itemized_bill_gate_v2(*, lines: List[Dict[str, Any]], require_rev_code: bool = False) -> Dict[str, Any]:
    findings = []
    missing_any = False
    for idx, line in enumerate(lines or []):
        if not isinstance(line, dict):
            raise ValueError(f"lines[{idx}] must be an object")
        missing = []
        # normalize common aliases
        code = line.get("code") or line.get("cpt") or line.get("hcpcs") or line.get("cpt_hcpcs")
        billed = line.get("billed_cents") if line.get("billed_cents") is not None else line.get("charged_cents", line.get("amount_cents"))
        dos = line.get("date_of_service") or line.get("dos") or line.get("service_date")
        npi = line.get("npi") or line.get("billing_npi") or line.get("provider_npi")
        if not _has(code): missing.append("code")
        if not _has(billed): missing.append("billed_cents")
        if not _has(dos): missing.append("date_of_service")
        if not _has(npi): missing.append("npi")
        if require_rev_code and not _has(line.get("rev_code") or line.get("revenue_code")):
            missing.append("rev_code")
        if not _has(line.get("units")):
            missing.append("units")
        if missing:
            missing_any = True
        findings.append({"index": idx, "missing_fields": missing, "status": "INCOMPLETE" if missing else "COMPLETE"})
    status = "REQUEST_ITEMIZED_BILL" if (missing_any or not lines) else "READY_FOR_DISPUTE_REVIEW"
    next_steps = []
    if status == "REQUEST_ITEMIZED_BILL":
        next_steps.append("Request a complete itemized bill (CPT/HCPCS, units, DOS, NPI, modifiers/rev codes, charge per line) before paying or disputing totals.")
    else:
        next_steps.append("Itemized-bill minimum fields present; proceed to MRF/GFE/benchmark variance review.")
    return {
        "engine": "itemized_bill_gate_v2",
        "line_count": len(lines or []),
        "incomplete_count": sum(1 for f in findings if f["status"] == "INCOMPLETE"),
        "status": status,
        "findings": findings,
        "next_steps": next_steps,
        "disclaimer": "Informational only. Verify provider billing records before dispute or payment.",
    }
