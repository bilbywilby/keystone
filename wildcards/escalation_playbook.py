"""Deterministic escalation router for direct-pay disputes (stdlib-only)."""
from __future__ import annotations

from typing import Any, Dict, List


def route_escalation(
    *,
    itemized_bill_ready: bool = False,
    over_benchmark: bool = False,
    ppdr_eligible: bool = False,
    section_501r_hold: bool = False,
    ncci_unbundled: bool = False,
    junk_fees: bool = False,
    provider_unresponsive: bool = False,
    packet: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    # convenience: derive signals from an autobuilder/packet result
    if isinstance(packet, dict):
        gate = packet.get("itemized_bill_gate") or {}
        dispute = packet.get("dispute") or {}
        junk = packet.get("junk_fees") or {}
        variance = (dispute.get("variance") or {}).get("totals") or {}
        ppdr = dispute.get("gfe_ppdr_eligibility") or {}
        gfe = dispute.get("gfe_drift") or {}
        itemized_bill_ready = itemized_bill_ready or (gate.get("status") == "READY_FOR_DISPUTE_REVIEW")
        over_benchmark = over_benchmark or bool(variance.get("over_band")) or bool(junk.get("flagged_count"))
        ppdr_eligible = ppdr_eligible or bool(ppdr.get("ppdr_eligible")) or bool(gfe.get("ppdr_eligible"))
        junk_fees = junk_fees or bool(junk.get("flagged_count"))
    actions: List[Dict[str, Any]] = []
    if not itemized_bill_ready:
        actions.append({"action": "REQUEST_ITEMIZED_BILL", "priority": 1, "evidence": ["bill", "DOS", "CPT/HCPCS", "units", "NPI"]})
    if section_501r_hold:
        actions.append({"action": "DEMAND_501R_FAP_HOLD", "priority": 1, "evidence": ["FAP policy request", "income/household docs", "ECA notice"]})
    if ncci_unbundled or junk_fees or over_benchmark:
        actions.append({"action": "SEND_WRITTEN_DISPUTE_COUNTER_OFFER", "priority": 2, "evidence": ["itemized bill", "MRF/GFE/cash benchmark", "coding flags", "counter-offer"]})
    if ppdr_eligible:
        actions.append({"action": "FILE_GFE_PPDR", "priority": 2, "evidence": ["GFE", "final bill", "payment proof/amount due", "filing window proof"]})
    if provider_unresponsive:
        actions.append({"action": "ESCALATE_COMPLAINT", "priority": 3, "evidence": ["dispute letter", "delivery proof", "timeline ledger", "response log"]})
    if not actions:
        actions.append({"action": "REVIEW_AND_NEGOTIATE", "priority": 3, "evidence": ["itemized bill", "posted cash price"]})
    actions.sort(key=lambda x: (x["priority"], x["action"]))
    return {
        "engine": "escalation_playbook",
        "actions": actions,
        "next_steps": [a["action"] for a in actions],
        "disclaimer": "Informational routing only. Verify forum eligibility, deadlines, and local/state rules before filing complaints.",
    }
