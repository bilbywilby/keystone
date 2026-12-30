"""Cash-settlement ladder / escrow-hold planner (stdlib-only).

Computes tiered settlement anchors from integer-cent inputs using Decimal/integers
only. Deterministic; no network. Informational only.
"""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional


def _cents(v: Any, field: str) -> int:
    if isinstance(v, bool):
        raise ValueError(f"{field} must not be boolean")
    if isinstance(v, int):
        return v
    if isinstance(v, str) and v.strip():
        s = v.strip()
        if "." in s:
            d = Decimal(s)
            return int((d * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        return int(s)
    raise ValueError(f"{field} must be integer cents or decimal string")


def _usd(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    a = abs(cents)
    return f"{sign}{a // 100}.{a % 100:02d}"


def build_ladder(
    *,
    billed_cents: int | str,
    medicare_cents: int | str | None = None,
    fmv_cents: int | str | None = None,
    mrf_p10_cents: int | str | None = None,
    mrf_p50_cents: int | str | None = None,
    cash_cents: int | str | None = None,
    prompt_pay_discount_pct: str = "0.05",
) -> Dict[str, Any]:
    billed = _cents(billed_cents, "billed_cents")
    if billed < 0:
        raise ValueError("billed_cents must be non-negative")
    discount = Decimal(prompt_pay_discount_pct)
    if discount < 0 or discount > 1:
        raise ValueError("prompt_pay_discount_pct must be between 0 and 1")

    anchors: List[Dict[str, Any]] = []
    def add(name: str, cents_val: Optional[int], basis: str) -> None:
        if cents_val is None:
            return
        if cents_val < 0:
            raise ValueError(f"{name} must be non-negative")
        anchors.append({
            "name": name,
            "cents": cents_val,
            "usd": _usd(cents_val),
            "pct_of_billed": str((Decimal(cents_val) / Decimal(billed) * Decimal("100")).quantize(Decimal("0.01"))) if billed else None,
            "basis": basis,
        })

    add("medicare_fmv_floor", _cents(medicare_cents, "medicare_cents") if medicare_cents is not None else None, "Medicare/FMV floor (verify locality/GPCI).")
    add("fmv_reference", _cents(fmv_cents, "fmv_cents") if fmv_cents is not None else None, "Fair market value reference.")
    add("mrf_p10", _cents(mrf_p10_cents, "mrf_p10_cents") if mrf_p10_cents is not None else None, "MRF 10th percentile allowed/cash reference.")
    add("mrf_p50", _cents(mrf_p50_cents, "mrf_p50_cents") if mrf_p50_cents is not None else None, "MRF median (50th percentile) reference.")
    add("posted_cash", _cents(cash_cents, "cash_cents") if cash_cents is not None else None, "Posted cash/self-pay price (verify MRF provenance).")

    # prompt-pay target: apply discount to lowest available anchor or billed
    base = min([a["cents"] for a in anchors], default=billed)
    prompt_target = int((Decimal(base) * (Decimal("1") - discount)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    add("prompt_pay_target", prompt_target, f"Lowest anchor minus {discount*Decimal('100')}% prompt-pay discount (negotiation anchor only).")

    anchors.sort(key=lambda a: (a["cents"], a["name"]))
    next_steps = [
        "Start with the recommended counter-offer anchor and request written settlement terms before paying.",
        "Attach supporting evidence (itemized bill, MRF/GFE/cash-price citations, coding/coverage notes) with the offer.",
    ]
    return {
        "billed_cents": billed,
        "billed_usd": _usd(billed),
        "anchors": anchors,
        "escrow_hold_checklist": [
            "Do not pay disputed balance in full before written hold/settlement terms.",
            "Request itemized bill + MRF/cash-price citation + coding review before offer.",
            "If paying partial amount, mark payment as 'partial/disputed' in writing and keep receipt.",
            "Confirm no waiver of PPDR/appeal/FDCPA rights in any settlement text.",
            "Preserve ledger hash/MANIFEST before sending packet.",
        ],
        "next_steps": next_steps,
        "disclaimer": "Informational negotiation planner only; not legal/financial advice. Confirm applicability and do not waive rights by partial payment.",
    }
