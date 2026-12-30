"""Deterministic EN/ES counter-offer and debt-validation packet generator (stdlib only)."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any

_CENT = Decimal("0.01")


def _fmt_usd(value: Any) -> str:
    if isinstance(value, bool):
        raise ValueError("Boolean is not valid currency")
    amt = Decimal(str(value)).quantize(_CENT, rounding=ROUND_HALF_UP)
    return f"${amt:,.2f}"


def build_bilingual_counter_offer(payload: dict[str, Any]) -> dict[str, Any]:
    """Generate deterministic EN/ES counter-offer and 15 U.S.C. 1692g validation notices.

    Expected payload keys:
      - account_ref: str
      - provider_or_collector: str
      - billed_amount: str|int|Decimal
      - counter_offer_amount: str|int|Decimal
      - benchmark_label: str (e.g. "Medicare MPFS / MRF p10")
      - response_deadline_days: int (default 30)
      - include_validation_demand: bool (default True)
    """
    ref = str(payload.get("account_ref") or "UNSPECIFIED").strip()
    entity = str(payload.get("provider_or_collector") or "Billing Entity").strip()
    billed = _fmt_usd(payload.get("billed_amount", "0.00"))
    offer = _fmt_usd(payload.get("counter_offer_amount", "0.00"))
    benchmark = str(payload.get("benchmark_label") or "published benchmark").strip()
    days = int(payload.get("response_deadline_days", 30))
    include_validation = bool(payload.get("include_validation_demand", True))

    en_body = (
        f"Re: Account {ref} — Counter-Offer & Dispute Notice to {entity}\n"
        f"Billed: {billed} | Counter-Offer: {offer} (Benchmark: {benchmark}).\n"
        f"Please provide an itemized CPT/HCPCS ledger and respond in writing within {days} days."
    )
    es_body = (
        f"Ref.: Cuenta {ref} — Contraoferta y Aviso de Disputa a {entity}\n"
        f"Facturado: {billed} | Contraoferta: {offer} (Referencia: {benchmark}).\n"
        f"Solicitamos un desglose detallado por CPT/HCPCS y respuesta por escrito en {days} días."
    )

    if include_validation:
        en_body += "\nPursuant to 15 U.S.C. § 1692g / Reg F, cease collection pending written validation."
        es_body += "\nConforme a 15 U.S.C. § 1692g / Reg. F, suspenda el cobro hasta validar por escrito."

    next_steps = [
        "Send the letter by a trackable method and keep a copy with exhibits (itemized bill, GFE/MRF evidence, EOBs).",
        "Do not admit liability or waive dispute/appeal/PPDR rights in payment notes.",
    ]
    if include_validation:
        next_steps.insert(0, "If this is third-party debt collection, send within the validation window and request debt validation under 15 U.S.C. §1692g / Reg F.")
    return {
        "engine": "bilingual_counter_offer",
        "account_ref": ref,
        "response_deadline_days": days,
        "include_validation_demand": include_validation,
        "en": en_body,
        "es": es_body,
        "next_steps": next_steps,
    }
