"""Minimal statute/rule compiler with temporal effective windows (stdlib-only)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any


REQUIRED_RULE_FIELDS = ("rule_id", "effective_from", "severity")
CITATION_FIELDS = ("source_citation", "authority")
ALLOWED_SEVERITIES = {"critical", "high", "medium", "low", "info"}


@dataclass(frozen=True)
class Rule:
    rule_id: str
    authority: str
    effective_from: str  # YYYY-MM-DD
    effective_to: str | None  # YYYY-MM-DD or None
    conditions: dict[str, Any]
    outcome: dict[str, Any]
    severity: str = "medium"
    source_citation: str = ""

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


def _is_iso_date(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        date.fromisoformat(value)
    except Exception:
        return False
    return True


def _citation_value(r: dict[str, Any]) -> str:
    for k in CITATION_FIELDS:
        v = r.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return ""


def validate_rule_dict(r: Any, *, index: int = 0) -> list[dict[str, Any]]:
    """Return all schema violations for a single rule dict (never raises)."""
    errs: list[dict[str, Any]] = []
    ctx = {"index": index, "rule_id": r.get("rule_id") if isinstance(r, dict) else None}

    def err(code: str, field: str, message: str) -> None:
        errs.append({**ctx, "code": code, "field": field, "message": message})

    if not isinstance(r, dict):
        return [{**ctx, "code": "RULE_NOT_OBJECT", "field": "", "message": "Rule must be a JSON object"}]

    rid = r.get("rule_id")
    if not isinstance(rid, str) or not rid.strip():
        err("MISSING_RULE_ID", "rule_id", "rule_id is required")

    if not _is_iso_date(r.get("effective_from")):
        err("MISSING_OR_INVALID_EFFECTIVE_FROM", "effective_from", "effective_from must be YYYY-MM-DD")

    eff_to = r.get("effective_to")
    if eff_to is not None and not _is_iso_date(eff_to):
        err("INVALID_EFFECTIVE_TO", "effective_to", "effective_to must be YYYY-MM-DD or null")
    if _is_iso_date(r.get("effective_from")) and _is_iso_date(eff_to):
        if date.fromisoformat(eff_to) < date.fromisoformat(r["effective_from"]):
            err("EFFECTIVE_WINDOW_INVERTED", "effective_to", "effective_to must be >= effective_from")

    if not _citation_value(r):
        err("MISSING_SOURCE_CITATION", "source_citation|authority", "source citation is required (authority or source_citation)")

    sev = r.get("severity")
    if not isinstance(sev, str) or not sev.strip():
        err("MISSING_SEVERITY", "severity", "severity is required")
    elif sev.strip().lower() not in ALLOWED_SEVERITIES:
        err("INVALID_SEVERITY", "severity", f"severity must be one of {sorted(ALLOWED_SEVERITIES)}")

    conditions = r.get("conditions", {})
    if not isinstance(conditions, dict):
        err("INVALID_CONDITIONS", "conditions", "conditions must be an object when present")
    outcome = r.get("outcome", {})
    if not isinstance(outcome, dict):
        err("INVALID_OUTCOME", "outcome", "outcome must be an object when present")

    return errs


def validate_rules(obj: Any) -> dict[str, Any]:
    """Validate a rule file payload. Returns all violations in one run.

    Accepts a JSON list of rules, or an object with a "rules" list.
    """
    errors: list[dict[str, Any]] = []
    if isinstance(obj, dict) and isinstance(obj.get("rules"), list):
        obj = obj["rules"]
    if not isinstance(obj, list):
        return {"ok": False, "rule_count": 0, "errors": [{"index": -1, "rule_id": None, "code": "RULES_NOT_LIST", "field": "", "message": "Rules payload must be a JSON list or object with rules[]"}]}
    for i, r in enumerate(obj):
        errors.extend(validate_rule_dict(r, index=i))
    # overlap detection (same conditions key+value signature not required; flag same rule_id duplicates and ambiguous identical-condition+overlapping-window)
    seen_ids: dict[str, int] = {}
    for i, r in enumerate(obj):
        if not isinstance(r, dict):
            continue
        rid = r.get("rule_id")
        if isinstance(rid, str) and rid.strip():
            if rid in seen_ids:
                errors.append({"index": i, "rule_id": rid, "code": "DUPLICATE_RULE_ID", "field": "rule_id", "message": f"duplicate rule_id also at index {seen_ids[rid]}"})
            else:
                seen_ids[rid] = i
    # overlap detector for same conditions signature
    def sig(r: dict[str, Any]) -> str:
        c = r.get("conditions", {})
        return json_dumps(c)
    def window(r: dict[str, Any]):
        try:
            a = date.fromisoformat(r.get("effective_from"))
            b = date.fromisoformat(r["effective_to"]) if r.get("effective_to") else date.max
            return a, b
        except Exception:
            return None
    for i in range(len(obj)):
        ri = obj[i]
        if not isinstance(ri, dict):
            continue
        wi = window(ri)
        if wi is None:
            continue
        for j in range(i + 1, len(obj)):
            rj = obj[j]
            if not isinstance(rj, dict):
                continue
            wj = window(rj)
            if wj is None:
                continue
            if sig(ri) != sig(rj):
                continue
            # overlap inclusive
            if wi[0] <= wj[1] and wj[0] <= wi[1]:
                errors.append({"index": j, "rule_id": rj.get("rule_id"), "code": "OVERLAPPING_EFFECTIVE_WINDOW", "field": "effective_from|effective_to", "message": f"rule overlaps same-condition rule index {i} ({ri.get('rule_id')})"})
    return {"ok": len(errors) == 0, "rule_count": len(obj), "errors": errors}


def json_dumps(obj: Any) -> str:
    import json
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def evaluate_rule(rule: Rule, *, on_date: str, facts: dict[str, Any]) -> dict[str, Any]:
    if not rule.is_effective(on_date):
        return {"rule_id": rule.rule_id, "status": "NOT_EFFECTIVE", "on_date": on_date}
    for k, expected in rule.conditions.items():
        if str(facts.get(k)) != str(expected):
            return {"rule_id": rule.rule_id, "status": "NOT_APPLICABLE", "failed_condition": k}
    return {"rule_id": rule.rule_id, "status": "APPLIES", "authority": rule.authority, "severity": rule.severity, "outcome": rule.outcome, "on_date": on_date}


def load_rules(obj: list[dict[str, Any]], *, strict: bool = False) -> list[Rule]:
    if strict:
        report = validate_rules(obj)
        if not report["ok"]:
            raise ValueError("Invalid rules: " + json_dumps(report["errors"]))
    rules = []
    for r in obj:
        if not isinstance(r, dict):
            continue
        authority = str(r.get("authority") or r.get("source_citation") or "")
        rules.append(Rule(
            rule_id=str(r.get("rule_id", "")),
            authority=authority,
            effective_from=str(r.get("effective_from", "")),
            effective_to=r.get("effective_to"),
            conditions=dict(r.get("conditions", {})) if isinstance(r.get("conditions", {}), dict) else {},
            outcome=dict(r.get("outcome", {})) if isinstance(r.get("outcome", {}), dict) else {},
            severity=str(r.get("severity", "medium")),
            source_citation=str(r.get("source_citation", authority)),
        ))
    return rules
