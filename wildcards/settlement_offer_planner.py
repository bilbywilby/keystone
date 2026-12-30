"""Deterministic direct-pay settlement offer planner (stdlib-only)."""
from __future__ import annotations

from typing import Any, Dict

from .cash_settlement_ladder import build_ladder
from .bilingual_counter_offer import build_bilingual_counter_offer


def plan_settlement_offer(
    *,
    account_ref: str,
    provider_or_collector: str,
    billed_cents: int | str,
    medicare_cents: int | str | None = None,
    fmv_cents: int | str | None = None,
    mrf_p10_cents: int | str | None = None,
    mrf_p50_cents: int | str | None = None,
    cash_cents: int | str | None = None,
    prompt_pay_discount_pct: str = "0.05",
    response_deadline_days: int = 30,
) -> Dict[str, Any]:
    ladder = build_ladder(
        billed_cents=billed_cents,
        medicare_cents=medicare_cents,
        fmv_cents=fmv_cents,
        mrf_p10_cents=mrf_p10_cents,
        mrf_p50_cents=mrf_p50_cents,
        cash_cents=cash_cents,
        prompt_pay_discount_pct=prompt_pay_discount_pct,
    )
    rec = None
    for a in ladder.get("anchors", []):
        if a.get("key") == "RECOMMENDED_COUNTER":
            rec = a.get("amount_cents")
            break
    rec = rec if rec is not None else billed_cents
    letter = build_bilingual_counter_offer({
        "account_ref": account_ref,
        "provider_or_collector": provider_or_collector,
        "billed_amount": f"{int(ladder['billed_cents'])/100:.2f}",
        "counter_offer_amount": f"{int(rec)/100:.2f}",
        "response_deadline_days": response_deadline_days,
        "include_validation_demand": False,
    })
    return {
        "engine": "settlement_offer_planner",
        "ladder": ladder,
        "recommended_counter_cents": int(rec),
        "letter": letter,
        "next_steps": (ladder.get("next_steps") or []) + (letter.get("next_steps") or []),
        "disclaimer": "Informational negotiation aid only. Verify amounts and rights before sending or paying.",
    }
