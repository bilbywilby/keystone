"""No Surprises Act (45 CFR 149) balance-billing risk flags (stdlib-only).

Deterministic, fail-closed checks for obvious OON/emergency balance-billing signals.
Not legal advice; flags indicate review-required conditions.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List

__all__ = [
    "NSA_BALANCE_BILLING_RISK",
    "PASS",
    "evaluate_nsa_claim",
    "format_nsa_result",
]

NSA_BALANCE_BILLING_RISK = "NSA_45_CFR_149_BALANCE_BILLING_RISK"
PASS = "PASS"


def _cents(value: Any, field: str) -> int:
    if isinstance(value, bool) or value is None:
        raise ValueError(f"{field} must be an integer cents value")
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().lstrip("-").isdigit():
        return int(value.strip())
    raise ValueError(f"{field} must be an integer cents value, got {value!r}")


def evaluate_nsa_claim(claim: Dict[str, Any]) -> Dict[str, object]:
    """Evaluate a claim dict for NSA balance-billing risk signals.

    Expected keys (minimal): emergency (bool), in_network (bool),
    billed_cents (int), qualifying_payment_amount_cents/qpa_cents (int),
    patient_balance_billing_cents (int).
    """
    if not isinstance(claim, dict):
        raise ValueError(f"claim must be a dict, got {type(claim)!r}")
    emergency = bool(claim.get("emergency"))
    in_network = bool(claim.get("in_network"))
    billed = _cents(claim.get("billed_cents", 0), "billed_cents")
    qpa = _cents(claim.get("qualifying_payment_amount_cents", claim.get("qpa_cents", 0)), "qualifying_payment_amount_cents")
    balance = _cents(claim.get("patient_balance_billing_cents", 0), "patient_balance_billing_cents")
    if min(billed, qpa, balance) < 0:
        raise ValueError("cents values must be non-negative")

    flags: List[str] = []
    # Conservative signal: OON emergency/ancillary-like case where patient is balance-billed above QPA context.
    if (not in_network) and emergency and balance > 0:
        flags.append(NSA_BALANCE_BILLING_RISK)
    # Also flag explicit OON balance billing when billed exceeds QPA and patient is asked to pay difference.
    if (not in_network) and balance > 0 and billed > qpa:
        if NSA_BALANCE_BILLING_RISK not in flags:
            flags.append(NSA_BALANCE_BILLING_RISK)

    if not flags:
        flags = [PASS]

    result = {
        "ok": flags == [PASS],
        "flags": flags,
        "emergency": emergency,
        "in_network": in_network,
        "billed_cents": billed,
        "qpa_cents": qpa,
        "patient_balance_billing_cents": balance,
    }
    result["summary"] = format_nsa_result(result)
    return result


def format_nsa_result(result: Dict[str, object]) -> str:
    flags = result.get("flags") or []
    if flags == [PASS]:
        return "PASS: no NSA 45 CFR 149 balance-billing risk flag."
    return "FLAGGED: " + ", ".join(str(f) for f in flags)
