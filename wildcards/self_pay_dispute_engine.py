"""Deterministic self-pay dispute composition engine (stdlib-only).

Composes MRF variance, GFE/PPDR drift, and cash-settlement ladder into one
packet-ready result. No network, no floats.
"""
from __future__ import annotations

from typing import Any, Dict, List

from .cash_settlement_ladder import build_ladder
from .gfe_drift_engine import evaluate_gfe_drift
from .mrf_variance_engine import evaluate_variance


def build_self_pay_dispute(
    *,
    billed_lines: List[Dict[str, Any]] | None = None,
    reference_rows: List[Dict[str, Any]] | None = None,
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
) -> Dict[str, Any]:
    billed_lines = list(billed_lines or [])
    reference_rows = list(reference_rows or [])
    gfe_lines = list(gfe_lines or [])
    actual_lines = list(actual_lines or [])

    variance = evaluate_variance(billed_lines=billed_lines, reference_rows=reference_rows) if (billed_lines or reference_rows) else None
    gfe = evaluate_gfe_drift(gfe_lines=gfe_lines, actual_lines=actual_lines, gfe_date=gfe_date, bill_date=bill_date, as_of=as_of) if (gfe_lines or actual_lines) else None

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
    # dedupe stable
    seen = set()
    deduped = []
    for c in reason_codes:
        if c not in seen:
            seen.add(c); deduped.append(c)

    return {
        "engine": "self_pay_dispute_engine",
        "variance": variance,
        "gfe_drift": gfe,
        "settlement_ladder": ladder,
        "reason_codes": deduped,
        "disclaimer": "Informational only. Verify MRF provenance, GFE eligibility, and rights before dispute/payment. Not legal/medical/financial advice.",
    }
