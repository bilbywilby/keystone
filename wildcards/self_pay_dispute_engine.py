"""Deterministic self-pay dispute composition engine (stdlib-only).

Composes MRF variance, GFE/PPDR drift, and cash-settlement ladder into one
packet-ready result. No network, no floats.
"""
from __future__ import annotations

from typing import Any, Dict, List

from .cash_settlement_ladder import build_ladder
from .gfe_drift_engine import evaluate_gfe_drift
from .mrf_provenance_guard import evaluate_mrf_rows
from .mrf_variance_engine import evaluate_variance
from .provenance_poison_pill import verify_provenance_records
from .gfe_ppdr_eligibility import evaluate_gfe_ppdr_eligibility


def build_self_pay_dispute(
    *,
    billed_lines: List[Dict[str, Any]] | None = None,
    reference_rows: List[Dict[str, Any]] | None = None,
    mrf_rows: List[Dict[str, Any]] | None = None,
    provenance_records: List[Dict[str, Any]] | None = None,
    gfe_lines: List[Dict[str, Any]] | None = None,
    actual_lines: List[Dict[str, Any]] | None = None,
    gfe_date: str | None = None,
    bill_date: str | None = None,
    as_of: str | None = None,
    billed_cents: int | str | None = None,
    medicare_cents: int | str | None = None,
    fmv_cents: int | str | None = None,
    mrf_p10_cents: int | str | None = None,
    mrf_p50_cents: int | str | None = None,
    cash_cents: int | str | None = None,
    prompt_pay_discount_pct: str = "0.05",
    mrf_max_age_days: int = 365,
    claim_lines: List[Dict[str, Any]] | None = None,
    gfe_items: List[Dict[str, Any]] | None = None,
    initial_bill_date: str | None = None,
    evaluation_date: str | None = None,
) -> Dict[str, Any]:
    billed_lines = list(billed_lines or [])
    reference_rows = list(reference_rows or [])
    gfe_lines = list(gfe_lines or [])
    actual_lines = list(actual_lines or [])
    mrf_rows = list(mrf_rows or [])
    provenance_records = list(provenance_records or [])

    mrf_guard_result = None
    if mrf_rows:
        mrf_guard_result = evaluate_mrf_rows(rows=mrf_rows, as_of=as_of, max_age_days=mrf_max_age_days)
        accepted_indexes = {int(r["index"]) for r in mrf_guard_result.get("accepted", [])}
        # only accepted rows flow into variance reference set; preserve original row objects
        for i, row in enumerate(mrf_rows):
            if i in accepted_indexes:
                reference_rows.append(row)

    provenance_result = None
    if provenance_records:
        provenance_result = verify_provenance_records({"records": provenance_records})

    variance = evaluate_variance(billed_lines=billed_lines, reference_rows=reference_rows) if (billed_lines or reference_rows) else None
    gfe = evaluate_gfe_drift(gfe_lines=gfe_lines, actual_lines=actual_lines, gfe_date=gfe_date, bill_date=bill_date, as_of=as_of) if (gfe_lines or actual_lines) else None

    ppdr = None
    ppdr_claims = list(claim_lines or [])
    ppdr_gfe = list(gfe_items or [])
    if ppdr_gfe:
        if not ppdr_claims:
            # fall back to actual_lines/billed_lines when explicit claim lines not provided
            ppdr_claims = list(actual_lines or billed_lines)
        ppdr = evaluate_gfe_ppdr_eligibility(
            claim_lines=ppdr_claims,
            gfe_items=ppdr_gfe,
            initial_bill_date=initial_bill_date or bill_date or gfe_date,
            evaluation_date=evaluation_date or as_of,
        )

    total_billed = billed_cents
    if total_billed is None and gfe is not None:
        total_billed = gfe.get("actual_total_cents")
    if total_billed is None and variance is not None:
        # sum billed cents from findings
        total_billed = sum(int(f.get("billed_cents") or 0) for f in variance.get("findings", []))

    ladder = build_ladder(
        billed_cents=total_billed if total_billed is not None else 0,
        medicare_cents=medicare_cents,
        fmv_cents=fmv_cents,
        mrf_p10_cents=mrf_p10_cents,
        mrf_p50_cents=mrf_p50_cents,
        cash_cents=cash_cents,
        prompt_pay_discount_pct=prompt_pay_discount_pct,
    ) if total_billed is not None else None

    reason_codes: List[str] = []
    if variance:
        reason_codes.extend([c for f in variance.get("findings", []) for c in (f.get("reason_codes") or [])])
    if gfe:
        reason_codes.extend(gfe.get("reason_codes") or [])
    if ppdr and ppdr.get("ppdr_eligible"):
        reason_codes.append("PPDR_ELIGIBLE_45_CFR_149_620")
    # dedupe stable
    seen = set()
    deduped = []
    for c in reason_codes:
        if c not in seen:
            seen.add(c); deduped.append(c)

    next_steps: List[str] = []
    if mrf_guard_result and mrf_guard_result.get("quarantined_count"):
        next_steps.append("Review quarantined MRF rows (stale/zero/missing-hash/unit mismatch) before citing prices.")
    if provenance_result and provenance_result.get("poison_pill_detected"):
        next_steps.append("Poison-pill/provenance mismatch detected; do not use quarantined records in dispute exhibits.")
    if ppdr and ppdr.get("ppdr_eligible"):
        next_steps.append("GFE PPDR appears eligible for at least one provider; collect GFE, itemized bill, and file within the 120-day window.")
    elif ppdr and any(p.get("threshold_met") for p in (ppdr.get("providers") or {}).values()):
        next_steps.append("GFE threshold met but PPDR window/date may block filing; verify initial bill date and evaluation date.")
    if gfe and gfe.get("ppdr_eligible"):
        next_steps.append("GFE drift indicates PPDR threshold met; confirm dates and provider scope.")
    if ladder and ladder.get("recommended_counter_cents") is not None:
        next_steps.append(f"Use the recommended counter-offer ({ladder.get('recommended_counter_cents')} cents) as a negotiation starting point; verify with source documents.")
    if not next_steps:
        next_steps.append("Add billed/reference/GFE inputs to generate a dispute summary, or verify existing inputs before taking action.")

    out: Dict[str, Any] = {
        "engine": "self_pay_dispute_engine",
        "variance": variance,
        "gfe_drift": gfe,
        "gfe_ppdr_eligibility": ppdr,
        "settlement_ladder": ladder,
        "reason_codes": deduped,
        "next_steps": next_steps,
        "disclaimer": "Informational only. Verify MRF provenance, GFE eligibility, and rights before dispute/payment. Not legal/medical/financial advice.",
    }
    if mrf_guard_result is not None:
        out["mrf_guard"] = {
            "accepted_count": mrf_guard_result.get("accepted_count", 0),
            "quarantined_count": mrf_guard_result.get("quarantined_count", 0),
            "quarantined": mrf_guard_result.get("quarantined", []),
        }
        out["quarantined_mrf_row_count"] = mrf_guard_result.get("quarantined_count", 0)
    if provenance_result is not None:
        out["provenance"] = {
            "verified_count": provenance_result.get("verified_count", 0),
            "quarantined_count": provenance_result.get("quarantined_count", 0),
            "quarantined": provenance_result.get("quarantined", []),
            "poison_pill_detected": provenance_result.get("poison_pill_detected", False),
        }
        out["quarantined_provenance_count"] = provenance_result.get("quarantined_count", 0)
    return out
