"""Integer-cent EOB ledger math (stdlib-only, fail-closed).

Uses integer cents only (no binary floats) to avoid drift.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict

__all__ = ["EobTotals", "multiply_cents_half_up", "compute_eob_totals"]


@dataclass(frozen=True)
class EobTotals:
    patient_responsibility_cents: int
    plan_paid_cents: int

    def as_dict(self) -> Dict[str, int]:
        return {
            "patient_responsibility_cents": self.patient_responsibility_cents,
            "plan_paid_cents": self.plan_paid_cents,
        }


def _non_negative_int(value: object, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field} must be an integer cents value")
    if value < 0:
        raise ValueError(f"{field} must be non-negative")
    return value


def multiply_cents_half_up(cents: int, percent: int) -> int:
    """percent of cents, rounded half-up to nearest cent."""
    c = _non_negative_int(cents, "cents")
    if isinstance(percent, bool) or not isinstance(percent, int):
        raise ValueError("percent must be an integer")
    if percent < 0:
        raise ValueError("percent must be non-negative")
    scaled = (Decimal(c) * Decimal(percent)) / Decimal(100)
    return int(scaled.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def compute_eob_totals(
    *,
    allowed_cents: int,
    deductible_cents: int,
    coinsurance_cents: int,
    copay_cents: int,
) -> EobTotals:
    """Compute patient responsibility and plan-paid cents (integer math only).

    Convention: patient = deductible + coinsurance + copay;
    plan_paid = allowed - deductible - coinsurance (copay tracked separately as patient-paid).
    Fails closed on negative inputs or deductible exceeding allowed.
    """
    allowed = _non_negative_int(allowed_cents, "allowed_cents")
    deductible = _non_negative_int(deductible_cents, "deductible_cents")
    coinsurance = _non_negative_int(coinsurance_cents, "coinsurance_cents")
    copay = _non_negative_int(copay_cents, "copay_cents")
    if deductible > allowed:
        raise ValueError("deductible_cents cannot exceed allowed_cents")
    if coinsurance > (allowed - deductible):
        raise ValueError("coinsurance_cents cannot exceed allowed_cents minus deductible_cents")

    patient_responsibility = deductible + coinsurance + copay
    plan_paid = allowed - deductible - coinsurance
    return EobTotals(patient_responsibility_cents=patient_responsibility, plan_paid_cents=plan_paid)
