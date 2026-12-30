"""Deterministic installment payment plan matrix (integer cents, stdlib-only)."""
from __future__ import annotations

from typing import Any, Dict, List


def _to_cents(v: Any, field: str) -> int:
    if isinstance(v, bool):
        raise ValueError(f"{field} must not be boolean")
    if isinstance(v, int):
        return v
    if isinstance(v, str) and v.strip():
        s = v.strip()
        if s.lstrip("-").isdigit():
            return int(s)
    raise ValueError(f"{field} must be integer cents")


def build_installment_plan_matrix(
    *,
    balance_cents: int | str,
    months_options: List[int] | None = None,
    min_monthly_cents: int = 2500,
) -> Dict[str, Any]:
    balance = _to_cents(balance_cents, "balance_cents")
    if balance < 0:
        raise ValueError("balance_cents must be non-negative")
    if isinstance(min_monthly_cents, bool) or not isinstance(min_monthly_cents, int) or min_monthly_cents < 0:
        raise ValueError("min_monthly_cents must be a non-negative integer")
    options = months_options or [3, 6, 12, 24]
    plans = []
    for m in options:
        if isinstance(m, bool) or not isinstance(m, int) or m <= 0:
            raise ValueError("months_options must contain positive integers")
        base = balance // m
        remainder = balance - (base * m)
        payments = [base] * m
        if m > 0:
            payments[-1] += remainder
        monthly = payments[0] if m > 0 else 0
        feasible = balance == 0 or monthly >= min_monthly_cents or m == 1
        plans.append({
            "months": m,
            "monthly_cents": monthly,
            "final_payment_cents": payments[-1] if payments else 0,
            "total_cents": sum(payments),
            "payments_cents": payments,
            "feasible": feasible,
            "reason_code": "OK" if feasible else "BELOW_MIN_MONTHLY",
        })
    next_steps = ["Offer a written 0%-interest installment plan only after disputing invalid charges and getting the balance corrected."]
    if balance > 0:
        next_steps.append("Do not authorize autopay; request written terms (no fees/interest, no waiver of disputes) before paying.")
    return {
        "engine": "installment_plan_matrix",
        "balance_cents": balance,
        "min_monthly_cents": min_monthly_cents,
        "plans": plans,
        "next_steps": next_steps,
        "disclaimer": "Informational only. Confirm terms in writing; do not waive dispute/appeal/PPDR rights.",
    }
