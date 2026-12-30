"""Autobuild a direct-pay dispute packet summary from local inputs (stdlib-only)."""
from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List

from .itemized_bill_gate_v2 import evaluate_itemized_bill_gate_v2
from .self_pay_dispute_engine import build_self_pay_dispute
from .junk_fee_detector import detect_junk_fees
from .split_bill_reconciler import reconcile_split_bills
from .escalation_playbook import route_escalation
from .coverage_charity_router import route_coverage_charity


def _sha(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()


def verify_packet_sha256(packet: Dict[str, Any]) -> bool:
    """Verify packet_sha256 over canonical JSON excluding the packet_sha256 field."""
    expected = packet.get("packet_sha256")
    if not isinstance(expected, str) or len(expected) != 64:
        return False
    payload = {k: v for k, v in packet.items() if k != "packet_sha256"}
    return _sha(payload) == expected


def autobuild_dispute_packet(
    *,
    case_id: str,
    billed_lines: List[Dict[str, Any]] | None = None,
    reference_rows: List[Dict[str, Any]] | None = None,
    mrf_rows: List[Dict[str, Any]] | None = None,
    provenance_records: List[Dict[str, Any]] | None = None,
    gfe_lines: List[Dict[str, Any]] | None = None,
    actual_lines: List[Dict[str, Any]] | None = None,
    gfe_items: List[Dict[str, Any]] | None = None,
    claim_lines: List[Dict[str, Any]] | None = None,
    invoices: List[Dict[str, Any]] | None = None,
    as_of: str | None = None,
    bill_date: str | None = None,
    billed_cents: int | str | None = None,
    medicare_cents: int | str | None = None,
    fmv_cents: int | str | None = None,
    mrf_p10_cents: int | str | None = None,
    mrf_p50_cents: int | str | None = None,
    cash_cents: int | str | None = None,
    section_501r: Dict[str, Any] | None = None,
    fap_profile: Dict[str, Any] | None = None,
    ncci_unbundled: bool = False,
    provider_unresponsive: bool = False,
) -> Dict[str, Any]:
    billed_lines = list(billed_lines or [])
    gate = evaluate_itemized_bill_gate_v2(lines=billed_lines)
    junk = detect_junk_fees(lines=billed_lines)
    split = reconcile_split_bills(gfe_lines=list(gfe_lines or []), invoices=list(invoices or [])) if invoices else None
    dispute = build_self_pay_dispute(
        billed_lines=billed_lines,
        reference_rows=list(reference_rows or []),
        mrf_rows=list(mrf_rows or []),
        provenance_records=list(provenance_records or []),
        gfe_lines=list(gfe_lines or []),
        actual_lines=list(actual_lines or []),
        gfe_items=list(gfe_items or []),
        claim_lines=list(claim_lines or billed_lines),
        as_of=as_of,
        bill_date=bill_date,
        initial_bill_date=bill_date,
        evaluation_date=as_of,
        billed_cents=billed_cents,
        medicare_cents=medicare_cents,
        fmv_cents=fmv_cents,
        mrf_p10_cents=mrf_p10_cents,
        mrf_p50_cents=mrf_p50_cents,
        cash_cents=cash_cents,
    )
    charity = route_coverage_charity(section_501r=section_501r, fap_profile=fap_profile) if (section_501r is not None or fap_profile is not None) else None
    section_501r_hold = bool(charity and charity.get("route") == "501R_FAP_HOLD")
    escalation = route_escalation(
        itemized_bill_ready=(gate.get("status") == "READY_FOR_DISPUTE_REVIEW"),
        over_benchmark=bool((dispute.get("variance") or {}).get("totals", {}).get("over_band")) or bool(junk.get("flagged_count")),
        ppdr_eligible=bool(((dispute.get("gfe_ppdr_eligibility") or {}).get("ppdr_eligible")) or ((dispute.get("gfe_drift") or {}).get("ppdr_eligible"))),
        section_501r_hold=section_501r_hold,
        ncci_unbundled=bool(ncci_unbundled),
        junk_fees=bool(junk.get("flagged_count")),
        provider_unresponsive=bool(provider_unresponsive),
    )
    packet = {
        "engine": "dispute_packet_autobuilder",
        "case_id": str(case_id),
        "itemized_bill_gate": gate,
        "junk_fees": junk,
        "split_bill": split,
        "dispute": dispute,
        "charity_route": charity,
        "escalation": escalation,
    }
    next_steps = []
    next_steps.extend(gate.get("next_steps") or [])
    if charity:
        next_steps.extend(charity.get("next_steps") or [])
    if gate.get("status") == "READY_FOR_DISPUTE_REVIEW":
        next_steps.extend(dispute.get("next_steps") or [])
        next_steps.extend(junk.get("next_steps") or [])
        if split: next_steps.extend(split.get("next_steps") or [])
    next_steps.extend(escalation.get("next_steps") or [])
    # dedupe
    seen=set(); deduped=[]
    for s in next_steps:
        if s not in seen: seen.add(s); deduped.append(s)
    packet["next_steps"] = deduped
    packet["disclaimer"] = "Informational only. Verify all amounts, codes, provenance, and deadlines before sending any dispute."
    packet["packet_sha256"] = _sha(packet)
    return packet
