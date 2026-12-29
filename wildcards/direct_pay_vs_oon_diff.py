"""Side-by-side direct-pay benchmark vs OON/NSA exposure (stdlib-only, informational)."""
from __future__ import annotations

from typing import Any, Dict, List

from .direct_pay_benchmark import benchmark_bill_lines
from .wc06_oon_sb1071 import simulate_oon_exposure


def compare_direct_pay_vs_oon(
    *,
    claim_id: str = "",
    lines: List[Dict[str, Any]] | None = None,
    billed_cents: int = 0,
    qpa_cents: int = 0,
    plan_paid_cents: int = 0,
    sb1071_cap_cents: int | None = None,
    has_act252_disclosure: bool = False,
    threshold_pct: int = 10,
    benchmark_source: str = "",
    benchmark_date: str = "",
) -> Dict[str, Any]:
    for name, val in (("billed_cents", billed_cents), ("qpa_cents", qpa_cents), ("plan_paid_cents", plan_paid_cents)):
        if isinstance(val, bool) or not isinstance(val, int):
            raise TypeError(f"{name} must be int cents")
        if val < 0:
            raise ValueError(f"{name} must be non-negative")
    if sb1071_cap_cents is not None and (isinstance(sb1071_cap_cents, bool) or not isinstance(sb1071_cap_cents, int) or sb1071_cap_cents < 0):
        raise TypeError("sb1071_cap_cents must be non-negative int or None")

    benchmark = benchmark_bill_lines(list(lines or []), threshold_pct=threshold_pct, benchmark_source=benchmark_source, benchmark_date=benchmark_date)
    oon = simulate_oon_exposure(billed_cents, qpa_cents, plan_paid_cents, sb1071_cap_cents=sb1071_cap_cents, has_act252_disclosure=bool(has_act252_disclosure))

    benchmark_total = int(benchmark.get("total_benchmark_cents", 0))
    billed_total = int(benchmark.get("total_billed_cents", 0)) if lines else billed_cents
    offer_tiers = {
        "benchmark_cents": benchmark_total,
        "benchmark_plus_threshold_cents": (benchmark_total * (100 + int(threshold_pct)) // 100),
        "billed_cents": billed_total,
    }
    issues: List[Dict[str, Any]] = []
    if not benchmark.get("source_verified"):
        issues.append({"code": "UNVERIFIED_BENCHMARK_SOURCE", "path": "benchmark"})
    # OON path is a math simulation only; mark as needing plan/EOB verification.
    issues.append({"code": "OON_TERMS_REQUIRE_VERIFICATION", "path": "oon"})

    return {
        "claim_id": claim_id,
        "ok": benchmark.get("ok", False) and len([i for i in issues if i["code"] != "OON_TERMS_REQUIRE_VERIFICATION"]) == 0,
        "direct_pay_benchmark": benchmark,
        "oon_exposure": oon,
        "offer_tiers_cents": offer_tiers,
        "comparison": {
            "billed_cents": billed_total,
            "benchmark_cents": benchmark_total,
            "oon_protected_liability_cents": oon.get("protected_liability_cents"),
            "oon_disputable_delta_cents": oon.get("disputable_delta_cents"),
            "direct_pay_flagged_overage_cents": benchmark.get("total_flagged_overage_cents"),
        },
        "issues": issues,
        "disclaimer": "Informational only, not legal or financial advice. Verify benchmark source/date, EOB/plan terms, and applicable notices before acting.",
    }
