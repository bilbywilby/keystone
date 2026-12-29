"""Configurable outpatient coinsurance-cap evaluation (stdlib-only).

Policy/rule identifiers and cap values are caller-supplied configuration.
This module does NOT assert an unverified statutory citation as settled law.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict

from .eob_ledger import _non_negative_int

__all__ = ["CapEvaluation", "evaluate_outpatient_cap"]


@dataclass(frozen=True)
class CapEvaluation:
    flagged: bool
    max_allowed_coinsurance_cents: int
    overcharge_cents: int
    policy_cap_bps: int
    rule_id: str
    provenance: str

    def as_dict(self) -> Dict[str, object]:
        return {
            "flagged": self.flagged,
            "max_allowed_coinsurance_cents": self.max_allowed_coinsurance_cents,
            "overcharge_cents": self.overcharge_cents,
            "policy_cap_bps": self.policy_cap_bps,
            "rule_id": self.rule_id,
            "provenance": self.provenance,
        }


def evaluate_outpatient_cap(
    *,
    allowed_cents: int,
    deductible_applied_cents: int,
    reported_coinsurance_cents: int,
    policy_coinsurance_cap_bps: int = 2000,
    rule_id: str = "CONFIG_OUTPATIENT_COINSURANCE_CAP",
    provenance: str = "UNVERIFIED_POLICY_FIXTURE",
) -> CapEvaluation:
    """Evaluate reported outpatient coinsurance against a configurable cap (bps).

    policy_coinsurance_cap_bps: 2000 = 20.00%. Caller must supply verified rule/provenance.
    """
    allowed = _non_negative_int(allowed_cents, "allowed_cents")
    deductible = _non_negative_int(deductible_applied_cents, "deductible_applied_cents")
    reported = _non_negative_int(reported_coinsurance_cents, "reported_coinsurance_cents")
    if isinstance(policy_coinsurance_cap_bps, bool) or not isinstance(policy_coinsurance_cap_bps, int):
        raise ValueError("policy_coinsurance_cap_bps must be an integer")
    if policy_coinsurance_cap_bps < 0:
        raise ValueError("policy_coinsurance_cap_bps must be non-negative")
    if deductible > allowed:
        raise ValueError("deductible_applied_cents cannot exceed allowed_cents")

    remaining = allowed - deductible
    cap_percent = Decimal(policy_coinsurance_cap_bps) / Decimal(100)
    max_allowed = int(
        ((Decimal(remaining) * cap_percent) / Decimal(100)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    )
    flagged = reported > max_allowed
    overcharge = (reported - max_allowed) if flagged else 0
    return CapEvaluation(
        flagged=flagged,
        max_allowed_coinsurance_cents=max_allowed,
        overcharge_cents=overcharge,
        policy_cap_bps=policy_coinsurance_cap_bps,
        rule_id=str(rule_id),
        provenance=str(provenance),
    )
