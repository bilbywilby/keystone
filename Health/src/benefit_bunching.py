"""Integer-cents benefit timing simulator (stdlib-only).

Purpose:
  Compare doing care now vs after deductible/OOP reset using integer cents only.
  This is informational math, not coverage/medical advice.

Use case:
  "Should we schedule this before year-end or after reset?" -> show both paths.
"""

from __future__ import annotations


def _i(name: str, v):
    if type(v) is not int or v < 0:
        raise ValueError(f"{name} must be non-negative integer cents")
    return v


def simulate_timing(*, allowed_cents: int, deductible_remaining_cents: int, oop_remaining_cents: int,
                    coinsurance_numerator: int, coinsurance_denominator: int) -> dict:
    """Return two deterministic scenarios (no floats)."""
    allowed = _i("allowed_cents", allowed_cents)
    ded_rem = _i("deductible_remaining_cents", deductible_remaining_cents)
    oop_rem = _i("oop_remaining_cents", oop_remaining_cents)
    if type(coinsurance_numerator) is not int or type(coinsurance_denominator) is not int or coinsurance_denominator <= 0 or coinsurance_numerator < 0:
        raise ValueError("coinsurance must be integer ratio with denominator > 0")

    def patient_resp(allowed_amt, ded, oop):
        deductible_applied = min(allowed_amt, ded)
        after_ded = allowed_amt - deductible_applied
        coins = (after_ded * coinsurance_numerator) // coinsurance_denominator  # integer cents
        pt = min(oop, deductible_applied + coins)
        plan = allowed_amt - pt
        return {"allowed_cents": allowed_amt, "patient_resp_cents": pt, "plan_paid_cents": plan,
                "deductible_applied_cents": deductible_applied, "coinsurance_cents": coins}

    now = patient_resp(allowed, ded_rem, oop_rem)
    reset = patient_resp(allowed, allowed, allowed)  # conservative: no prior accumulation
    return {
        "scenario_now": now,
        "scenario_after_reset": reset,
        "difference_patient_resp_cents": reset["patient_resp_cents"] - now["patient_resp_cents"],
        "note": "Informational math only; confirm with plan/EOC/accumulator.",
    }
