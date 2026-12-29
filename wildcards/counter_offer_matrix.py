"""Deterministic counter-offer/BATNA-style ladder (integer cents, informational)."""
from __future__ import annotations
from typing import Any, Dict, List


def _cents(v: Any, name: str) -> int:
    if isinstance(v, bool) or not isinstance(v, int) or v < 0:
        raise TypeError(f"{name} must be non-negative int cents")
    return v


def build_counter_offer_matrix(*, billed_cents: int, benchmark_cents: int = 0, posted_cash_cents: int = 0, state_median_cents: int = 0, threshold_pct: int = 10) -> Dict[str, Any]:
    billed = _cents(billed_cents, "billed_cents")
    refs: List[Dict[str, Any]] = []
    for label, val in [("posted_cash", posted_cash_cents), ("state_median", state_median_cents), ("benchmark", benchmark_cents)]:
        v = _cents(val, f"{label}_cents")
        if v > 0:
            refs.append({"source": label, "cents": v, "ceiling_plus_threshold_cents": v * (100 + threshold_pct) // 100})
    lowest = min(refs, key=lambda r: r["cents"]) if refs else None
    return {
        "ok": lowest is not None,
        "billed_cents": billed,
        "threshold_pct": threshold_pct,
        "references": refs,
        "lowest_reference": lowest,
        "offer_tiers_cents": {
            "lowest_reference_cents": (lowest["cents"] if lowest else None),
            "lowest_reference_plus_threshold_cents": (lowest["ceiling_plus_threshold_cents"] if lowest else None),
            "billed_cents": billed,
        },
        "issues": [] if lowest else [{"code": "UNVERIFIED_BENCHMARK_SOURCE", "message": "No reference benchmark cents provided"}],
        "disclaimer": "Informational only, not legal or financial advice. Verify benchmark source/date before using any offer figure.",
    }
