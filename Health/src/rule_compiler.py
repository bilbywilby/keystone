"""Minimal statute/rule compiler with temporal effective windows (stdlib-only)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any


@dataclass(frozen=True)
class Rule:
    rule_id: str
    authority: str
    effective_from: str  # YYYY-MM-DD
    effective_to: str | None  # YYYY-MM-DD or None
    conditions: dict[str, Any]
    outcome: dict[str, Any]

    def is_effective(self, on_date: str) -> bool:
        d = date.fromisoformat(on_date)
        start = date.fromisoformat(self.effective_from)
        if d < start:
            return False
        if self.effective_to:
            end = date.fromisoformat(self.effective_to)
            if d > end:
                return False
        return True


def evaluate_rule(rule: Rule, *, on_date: str, facts: dict[str, Any]) -> dict[str, Any]:
    if not rule.is_effective(on_date):
        return {"rule_id": rule.rule_id, "status": "NOT_EFFECTIVE", "on_date": on_date}
    for k, expected in rule.conditions.items():
        if str(facts.get(k)) != str(expected):
            return {"rule_id": rule.rule_id, "status": "NOT_APPLICABLE", "failed_condition": k}
    return {"rule_id": rule.rule_id, "status": "APPLIES", "authority": rule.authority, "outcome": rule.outcome, "on_date": on_date}


def load_rules(obj: list[dict[str, Any]]) -> list[Rule]:
    rules = []
    for r in obj:
        rules.append(Rule(
            rule_id=str(r["rule_id"]),
            authority=str(r.get("authority", "")),
            effective_from=str(r["effective_from"]),
            effective_to=r.get("effective_to"),
            conditions=dict(r.get("conditions", {})),
            outcome=dict(r.get("outcome", {})),
        ))
    return rules
