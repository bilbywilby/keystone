"""Statutory precedence/conflict resolver (stdlib-only).

Models rules as a small graph with scope/effective dates/precedence.
Produces explicit conflict traces instead of silent overrides.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, Dict, List, Mapping, Optional

__all__ = ["Rule", "resolve_rules", "default_pa_federal_rules"]


@dataclass(frozen=True)
class Rule:
    rule_id: str
    authority: str  # "federal" | "state" | "contract" | "policy"
    topic: str
    citation: str
    precedence: int  # higher wins when same scope
    effective_from: Optional[str] = None
    effective_to: Optional[str] = None
    requires: tuple[str, ...] = ()
    notes: str = ""


def _active(rule: Rule, on_date: Optional[str]) -> bool:
    if on_date is None:
        return True
    d = date.fromisoformat(on_date)
    if rule.effective_from and d < date.fromisoformat(rule.effective_from):
        return False
    if rule.effective_to and d > date.fromisoformat(rule.effective_to):
        return False
    return True


def resolve_rules(rules: List[Rule], *, topic: str, on_date: Optional[str] = None) -> Dict[str, Any]:
    """Resolve applicable rules for a topic with explicit conflict trace."""
    applicable = [r for r in rules if r.topic == topic and _active(r, on_date)]
    # sort by precedence desc, then authority stability
    ordered = sorted(applicable, key=lambda r: (-r.precedence, r.authority, r.rule_id))
    winner = ordered[0] if ordered else None
    conflicts = []
    for r in ordered[1:]:
        if winner and r.precedence == winner.precedence and r.citation != winner.citation:
            conflicts.append({"rule_id": r.rule_id, "reason": "same_precedence_conflict", "winner": winner.rule_id})
        else:
            conflicts.append({"rule_id": r.rule_id, "reason": "lower_precedence", "winner": winner.rule_id if winner else None})
    missing_requirements: List[str] = []
    if winner:
        for req in winner.requires:
            missing_requirements.append(f"UNVERIFIED_OR_MISSING:{req}")
    return {
        "schema_version": "1.0",
        "topic": topic,
        "on_date": on_date,
        "winner": winner.rule_id if winner else None,
        "winner_citation": winner.citation if winner else None,
        "applied": [r.rule_id for r in ordered],
        "conflicts": conflicts,
        "missing_requirements": missing_requirements,
        "trace": [
            {"rule_id": r.rule_id, "authority": r.authority, "citation": r.citation, "precedence": r.precedence, "effective_from": r.effective_from, "effective_to": r.effective_to}
            for r in ordered
        ],
        "review_required": True,
    }


def default_pa_federal_rules() -> List[Rule]:
    """Starter rule graph (verify citations/effective dates before legal use)."""
    return [
        Rule("NSA_OON_EMERGENCY", "federal", "balance_billing", "45 CFR Part 149 (No Surprises Act) - VERIFY", precedence=100, effective_from="2022-01-01", notes="OON emergency/ancillary protections; verify applicability."),
        Rule("PA_ACT_252_2023", "state", "billing_disclosure", "PA Act 252 of 2023 - VERIFY SCOPE", precedence=50, effective_from="2023-01-01", notes="Insurance data security (not a coinsurance cap); verify relevance before use."),
        Rule("PA_SB1071_CONFIG", "state", "coinsurance_cap", "PA SB 1071 - UNVERIFIED/CONFIG", precedence=50, notes="Config placeholder only; not asserted as enacted settled law."),
        Rule("FDCPA_VALIDATION", "federal", "debt_collection", "15 U.S.C. 1692g / Reg F - VERIFY", precedence=90, effective_from="1978-03-20"),
        Rule("PA_SOL_CONTRACT_4Y", "state", "statute_of_limitations", "42 Pa.C.S. § 5525(a) (4-year contract) - VERIFY", precedence=60),
        Rule("IRC_501R", "federal", "charity_care", "26 U.S.C. § 501(r) - VERIFY", precedence=80, effective_from="2010-03-23"),
    ]
