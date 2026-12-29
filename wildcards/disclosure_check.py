"""Disclosure-presence checks for EOB/notice packets (stdlib-only).

Checks are configuration-driven. Do not label a disclosure set as a confirmed
statutory requirement unless the caller supplies verified rule provenance.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Set

__all__ = ["DisclosureEvaluation", "evaluate_disclosures", "DEFAULT_REQUIRED_DISCLOSURES"]

DEFAULT_REQUIRED_DISCLOSURES = frozenset({
    "NETWORK_STATUS",
    "QUALIFYING_PAYMENT_AMOUNT",
    "APPEAL_RIGHTS",
})


@dataclass(frozen=True)
class DisclosureEvaluation:
    is_complete: bool
    missing_disclosures: tuple[str, ...]
    required: tuple[str, ...]
    provenance: str

    def as_dict(self) -> Dict[str, object]:
        return {
            "is_complete": self.is_complete,
            "missing": list(self.missing_disclosures),
            "required": list(self.required),
            "provenance": self.provenance,
        }


def _norm_name(name: object) -> str:
    if not isinstance(name, str) or not name.strip():
        raise ValueError(f"disclosure name must be a non-empty string, got {name!r}")
    return name.strip().upper()


def evaluate_disclosures(
    present_notices: Iterable[str],
    *,
    required: Iterable[str] = DEFAULT_REQUIRED_DISCLOSURES,
    provenance: str = "UNVERIFIED_POLICY_FIXTURE",
) -> DisclosureEvaluation:
    """Return missing required disclosures (sorted, deterministic)."""
    present: Set[str] = {_norm_name(n) for n in present_notices}
    required_set = tuple(sorted({_norm_name(n) for n in required}))
    missing = tuple(name for name in required_set if name not in present)
    return DisclosureEvaluation(
        is_complete=not missing,
        missing_disclosures=missing,
        required=required_set,
        provenance=str(provenance),
    )
