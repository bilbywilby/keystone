#!/usr/bin/env python3
"""
501(r)/ECA Moratorium Preflight (Wave 3)
Cross-checks facility identifiers & billing dates against FAP/ECA windows
before generating debt-validation letters — protects patients from improper
collection escalation.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class PreflightResult:
    blocked: bool
    codes: tuple[str, ...]


def preflight_collections_letter(
    facility_501r: bool,
    fap_determination_pending: bool,
    eca_window_active: bool,
    statement_date: date,
    as_of: date,
) -> PreflightResult:
    """Return blocked=True when any of the following obtain:

    * IRC 501(r) FAP determination is pending for a facility that holds
      501(r) status.
    * An ECA (Excess-Cost-Adjustment) moratorium window is active.
    * The statement date lies in the future relative to the 'as_of' date.
    """
    codes: list[str] = []
    if facility_501r and fap_determination_pending:
        codes.append("IRC_501R_FAP_PENDING")
    if eca_window_active:
        codes.append("ECA_MORATORIUM_ACTIVE")
    if (as_of - statement_date).days < 0:
        codes.append("FUTURE_STATEMENT_DATE")
    return PreflightResult(blocked=bool(codes), codes=tuple(codes))