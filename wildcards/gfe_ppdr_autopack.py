"""Build a GFE/PPDR-ready evidence pack from local inputs (stdlib-only)."""
from __future__ import annotations

from typing import Any, Dict, List

from .gfe_drift_engine import evaluate_gfe_drift
from .gfe_ppdr_eligibility import evaluate_gfe_ppdr_eligibility


def build_gfe_ppdr_autopack(
    *,
    gfe_lines: List[Dict[str, Any]] | None = None,
    actual_lines: List[Dict[str, Any]] | None = None,
    claim_lines: List[Dict[str, Any]] | None = None,
    gfe_items: List[Dict[str, Any]] | None = None,
    gfe_date: str | None = None,
    bill_date: str | None = None,
    initial_bill_date: str | None = None,
    as_of: str | None = None,
    evaluation_date: str | None = None,
) -> Dict[str, Any]:
    gfe_lines = list(gfe_lines or [])
    actual_lines = list(actual_lines or [])
    drift = evaluate_gfe_drift(gfe_lines=gfe_lines, actual_lines=actual_lines, gfe_date=gfe_date, bill_date=bill_date or initial_bill_date, as_of=as_of or evaluation_date) if (gfe_lines or actual_lines) else None
    eligibility = evaluate_gfe_ppdr_eligibility(
        claim_lines=list(claim_lines or actual_lines or []),
        gfe_items=list(gfe_items or gfe_lines or []),
        initial_bill_date=initial_bill_date or bill_date or gfe_date,
        evaluation_date=evaluation_date or as_of,
    ) if (gfe_items or gfe_lines) else None
    next_steps = []
    if eligibility and eligibility.get("ppdr_eligible"):
        next_steps.append("PPDR appears eligible: assemble GFE, itemized bill, proof of payment/amount billed, and submit within the 120-day window.")
    elif eligibility:
        next_steps.extend(eligibility.get("next_steps") or [])
    elif drift and drift.get("ppdr_eligible"):
        next_steps.append("Delta exceeds $400; confirm provider-scope and initial-bill date to compute PPDR eligibility.")
    else:
        next_steps.append("Provide GFE and final billed lines/items with dates to evaluate PPDR eligibility.")
    return {
        "engine": "gfe_ppdr_autopack",
        "gfe_drift": drift,
        "ppdr_eligibility": eligibility,
        "next_steps": next_steps,
        "disclaimer": "Informational only. Confirm self-pay/uninsured PPDR eligibility, provider scope, and filing deadline before submission.",
    }
