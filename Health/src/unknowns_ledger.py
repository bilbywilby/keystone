"""Fail-closed 'unknowns ledger' for missing contract terms (stdlib-only).

Purpose:
  Do not guess deductibles/OOP max/coinsurance when contract inputs are missing.
  Emit explicit UNVERIFIED_* blockers so reports stay honest.

Use case:
  EOB is present but SBC/EOC/accumulator is missing -> math is partial, not final.
"""

from __future__ import annotations

REQUIRED_TERMS = (
    "deductible_remaining_cents",
    "oop_remaining_cents",
    "coinsurance_percent",
    "copay_cents",
)


def build_unknowns_ledger(known: dict) -> dict:
    missing = [k for k in REQUIRED_TERMS if k not in known or known[k] is None]
    blockers = [f"UNVERIFIED_CONTRACT_TERM:{k}" for k in missing]
    # fail closed: no defaults fabricated
    return {
        "status": "BLOCKED" if blockers else "OK",
        "missing_terms": missing,
        "blockers": blockers,
        "known_terms": {k: known[k] for k in REQUIRED_TERMS if k in known and known[k] is not None},
    }
