"""Fail-closed gate: block dispute compilation until itemized bill is complete.

Informational only, not legal advice. Emits a demand/hold template when blocked.
"""
from __future__ import annotations

from typing import Any, Dict, List

from .itemized_bill_completeness import check_itemized_bill_completeness


def evaluate_itemized_bill_gate(*, claim_id: str = "", provider_name: str = "", provider_npi: str = "", lines: List[Dict[str, Any]] | None = None, facility: str = "", service_dates: str = "") -> Dict[str, Any]:
    rows = list(lines or [])
    completeness = check_itemized_bill_completeness(lines=rows, claim_id=claim_id, provider_name=provider_name, provider_npi=provider_npi)
    no_lines = len(rows) == 0
    blocked = (not bool(completeness.get("ok"))) or no_lines
    if no_lines:
        # fail-closed: summary-only/no lines cannot be dispute-compiled
        completeness = dict(completeness)
        issues = list(completeness.get("issues") or [])
        issues.append({"code": "MISSING_ITEMIZED_LINES"})
        completeness["issues"] = issues
        completeness["issue_count"] = len(issues)
        completeness["ok"] = False
        completeness["next_step"] = "request_itemized_bill_or_fix_fields"
    demand = None
    if blocked:
        demand = {
            "template": "ITEMIZED_BILL_DEMAND_AND_HOLD",
            "claim_id": claim_id,
            "facility": facility,
            "provider_name": provider_name,
            "provider_npi": provider_npi,
            "service_dates": service_dates,
            "requested_fields": ["itemized_line_items", "cpt_hcpcs_or_revenue_codes", "units", "dates_of_service", "billed_amounts_cents", "provider_npi_name", "diagnosis_codes_if_available"],
            "hold_requested": True,
            "message": "Please provide a complete itemized statement (codes, units, DOS, billed amounts) and pause collections activity while the bill is reviewed/disputed. (Informational template; verify applicable rights.)",
        }
    return {
        "ok": not blocked,
        "blocked": blocked,
        "status": "BLOCKED_NEEDS_ITEMIZED_BILL" if blocked else "READY_FOR_DISPUTE_REVIEW",
        "claim_id": claim_id,
        "completeness": completeness,
        "demand_template": demand,
        "next_step": "send_itemized_bill_demand" if blocked else "proceed_to_dispute_compile",
        "disclaimer": "Informational only, not legal or financial advice. Verify required notice/hold rights under applicable law before sending.",
    }
