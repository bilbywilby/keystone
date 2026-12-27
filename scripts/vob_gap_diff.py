#!/usr/bin/env python3
"""
VoB Contract-Gap Diffing (Wave 3)
Compares SBC/EOC fields against VoB (View of Benefits) and renders missing
terms as *blocking chips* rather than prose, forcing verification before
benefit bunching or appeal filing.
"""

from __future__ import annotations

from dataclasses import dataclass


REQUIRED_VOB_FIELDS = (
    "in_network_deductible_remaining",
    "out_of_network_coinsurance_pct",
    "prior_auth_required",
    "appeal_window_days",
)


@dataclass(frozen=True)
class BlockingChip:
    field: str
    code: str
    blocking: bool


def diff_vob_gaps(vob_record: dict[str, object]) -> list[BlockingChip]:
    """Return a list of *blocking* chips for every required VoB field that is
    missing (None) or empty ("") in the record. Each chip carries an
    UNVERIFIED_CONTRACT_TERM code so the UI can render it as a red
    'missing-field' chip that must be resolved before the claim proceeds."""
    chips: list[BlockingChip] = []
    for field in REQUIRED_VOB_FIELDS:
        val = vob_record.get(field)
        if val is None or val == "":
            chips.append(
                BlockingChip(field=field, code="UNVERIFIED_CONTRACT_TERM", blocking=True)
            )
    return chips