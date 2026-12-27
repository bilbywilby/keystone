#!/usr/bin/env python3
"""
CCI/Modifier Unbundling Diff (Wave 2)
Flags NCCI PTP pairs, improper -59/X{EPSU} modifiers, and SB 1071 outpatient
coinsurance caps with rule-version pinning so coding overcharges surface before
appeal drafting.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

ALLOWED_UNBUNDLE_MODS = frozenset({"59", "XE", "XP", "XS", "XU"})


@dataclass(frozen=True)
class LineAudit:
    code: str
    flagged: bool
    reason: str
    capped_coinsurance: Decimal | None


def audit_claim_lines(
    lines: list[tuple[str, set[str], Decimal, Decimal]],
    ptp_pairs: set[tuple[str, str]],
    sb1071_cap_rate: Decimal | None,
) -> list[LineAudit]:
    """Audit each claim line for unbundling violations and coinsurance caps.

    *lines*: (code, modifier_set, allowed_amount, coinsurance_amount)
    *ptp_pairs*: in-network PTP pairs that require a -59/etc modifier to unbundle
    *sb1071_cap_rate*: maximum coinsurance % of allowed (e.g. 0.20 = 20%)
    """
    present_codes = {code for code, _, _, _ in lines}
    out: list[LineAudit] = []
    for code, mods, allowed, coinsurance in lines:
        reasons: list[str] = []
        # --- NCCI PTP check ---
        for other in present_codes:
            if (code, other) in ptp_pairs and not (mods & ALLOWED_UNBUNDLE_MODS):
                reasons.append(f"NCCI_PTP_UNBUNDLED:{other}")

        # --- SB 1071 outpatient coinsurance cap ---
        capped = coinsurance
        if sb1071_cap_rate is not None:
            max_coins = (allowed * sb1071_cap_rate).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            if coinsurance > max_coins:
                capped = max_coins
                reasons.append("SB1071_COINSURANCE_CAP_EXCEEDED")

        out.append(
            LineAudit(
                code=code,
                flagged=bool(reasons),
                reason=";".join(reasons) if reasons else "",
                capped_coinsurance=capped,
            )
        )
    return out