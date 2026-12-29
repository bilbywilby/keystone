from __future__ import annotations

FORMS_PACKET_INDEX = ("KH-IDX", "KH-01", "KH-02", "KH-03", "KH-04", "KH-05", "KH-06", "KH-07", "KH-08", "KH-09", "KH-10", "KH-11")


def evaluate_fap_eligibility(
    household_income_cents: int,
    fpl_threshold_cents: int,
    eca_complete: bool,
) -> dict[str, object]:
    eligible = household_income_cents <= fpl_threshold_cents
    return {
        "fap_eligible": eligible,
        "billing_hold_recommended": eligible and not eca_complete,
        "packet_forms": list(FORMS_PACKET_INDEX),
    }
