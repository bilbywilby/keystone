"""Packet completeness & leverage scorer (stdlib-only).

Scores a case on missing artifacts and applicable statutes with next-action checklist.
Deterministic, human-readable.
"""
from __future__ import annotations

from typing import Any, Dict, List, Mapping, Sequence

__all__ = ["score_case"]

REQUIRED_ARTIFACTS = [
    "itemized_bill",
    "eob",
    "network_status",
    "facility_disclosure",
    "claim_number",
    "service_date",
]

STATUTE_LEVERS = {
    "NSA": {"label": "No Surprises Act (45 CFR 149)", "action": "Check OON/emergency balance-billing and QPA notice."},
    "PA_CAP": {"label": "PA outpatient coinsurance cap (config/verify)", "action": "Compare reported coinsurance to verified cap rule."},
    "501R": {"label": "501(r) financial assistance/collection", "action": "Check FAP/extraordinary collection actions and eligibility."},
    "FDCPA": {"label": "FDCPA/FCEUA debt validation", "action": "Check validation notice, timing, and collector conduct."},
    "SOL": {"label": "Statute of limitations (verify state/contract)", "action": "Verify accrual/tolling before payment/admission."},
}


def score_case(case: Mapping[str, Any]) -> Dict[str, Any]:
    """Score case completeness and leverage.

    case fields (optional): artifacts/present_artifacts (list[str]), statutes/applicable_statutes (list[str]),
    flags (list[str]).
    """
    present = {str(x).strip().lower() for x in (case.get("artifacts") or case.get("present_artifacts") or []) if str(x).strip()}
    missing = [a for a in REQUIRED_ARTIFACTS if a not in present]
    statutes = [str(x).strip().upper() for x in (case.get("statutes") or case.get("applicable_statutes") or []) if str(x).strip()]
    known = []
    next_actions: List[str] = []
    for s in statutes:
        info = STATUTE_LEVERS.get(s)
        if info:
            known.append({"code": s, **info})
            next_actions.append(f"[{s}] {info['action']}")
    for a in missing:
        next_actions.append(f"Collect missing artifact: {a}")
    flags = [str(x) for x in (case.get("flags") or [])]
    completeness = round((len(REQUIRED_ARTIFACTS) - len(missing)) / len(REQUIRED_ARTIFACTS), 3)
    score = max(0, min(100, int(completeness * 60) + min(len(known) * 8, 40) - min(len(flags) * 2, 20)))
    return {
        "schema_version": "1.0",
        "completeness": completeness,
        "score": score,
        "missing_artifacts": missing,
        "applicable_statutes": known,
        "flags_count": len(flags),
        "next_actions": next_actions,
        "summary": f"Score {score}/100; missing {len(missing)} artifact(s); {len(known)} statute lever(s).",
    }
