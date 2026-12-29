from __future__ import annotations


def simulate_oon_exposure(
    billed_cents: int,
    qpa_cents: int,
    plan_paid_cents: int,
    sb1071_cap_cents: int | None = None,
    has_act252_disclosure: bool = False,
) -> dict[str, object]:
    for name, val in (("billed_cents", billed_cents), ("qpa_cents", qpa_cents), ("plan_paid_cents", plan_paid_cents)):
        if val < 0:
            raise ValueError(f"{name} must be non-negative")
    nsa_balance_bill_cents = max(0, billed_cents - qpa_cents - plan_paid_cents) if not has_act252_disclosure else 0
    effective_cap = sb1071_cap_cents if sb1071_cap_cents is not None else nsa_balance_bill_cents
    protected_liability_cents = min(nsa_balance_bill_cents, max(0, effective_cap))
    return {
        "nsa_balance_bill_cents": nsa_balance_bill_cents,
        "protected_liability_cents": protected_liability_cents,
        "disputable_delta_cents": max(0, nsa_balance_bill_cents - protected_liability_cents),
    }
