"""#W2: Preflight gate before dispute packet generation."""
from __future__ import annotations

from typing import Any, Dict, List

from .wc02_reconcile_graph import reconcile_claim_eob
from .wc03_statutory_clock import evaluate_clocks
from .wc06_oon_sb1071 import simulate_oon_exposure
from .wc09_gatekeeper import lint_report_text
from .dispute_packet_builder import build_packet_request


def preflight_packet(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Run cross-checks and return block/fix-next actions."""
    payload = payload or {}
    issues: List[Dict[str, str]] = []

    lines = payload.get("lines")
    if isinstance(lines, list) and lines:
        rec = reconcile_claim_eob(lines)
        for c in rec.get("conflicts") or []:
            issues.append({"code": str(c.get("reason")), "severity": "high", "source": "wc02_reconcile"})

    clock = payload.get("clock")
    if isinstance(clock, dict) and clock.get("service_date") and clock.get("as_of"):
        try:
            ev = evaluate_clocks(__import__('datetime').date.fromisoformat(clock['service_date']), __import__('datetime').date.fromisoformat(clock['as_of']), toll_days=int(clock.get('toll_days',0)), appeal_window_days=int(clock.get('appeal_window_days',180)))
            if ev.get("pa_sol_expired"):
                issues.append({"code": "pa_sol_expired", "severity": "high", "source": "wc03_clock"})
        except Exception:
            issues.append({"code": "invalid_clock_input", "severity": "medium", "source": "wc03_clock"})

    oon = payload.get("oon")
    if isinstance(oon, dict) and {"billed_cents","qpa_cents","plan_paid_cents"}.issubset(oon.keys()):
        try:
            sim = simulate_oon_exposure(int(oon['billed_cents']), int(oon['qpa_cents']), int(oon['plan_paid_cents']), sb1071_cap_cents=oon.get('sb1071_cap_cents'), has_act252_disclosure=bool(oon.get('has_act252_disclosure', False)))
            if int(sim.get("disputable_delta_cents", 0)) < 0:
                issues.append({"code": "negative_disputable_delta", "severity": "high", "source": "wc06_oon"})
        except Exception:
            issues.append({"code": "invalid_oon_input", "severity": "medium", "source": "wc06_oon"})

    text = str(payload.get("draft_text") or "")
    if text.strip():
        gate = lint_report_text(text, cohort_size=int(payload.get("cohort_size", 5)), min_k=int(payload.get("min_k", 5)))
        if not gate.get("passed"):
            issues.append({"code": "gatekeeper_block", "severity": "high", "source": "wc09_gatekeeper"})

    req = payload.get("packet_request") or {}
    packet_ok = True
    packet_error = None
    try:
        build_packet_request(str(req.get("claim_id_hash") or ""), str(req.get("template_id") or ""), req.get("finding_ids") or [], req.get("evidence_ids") or [], str(req.get("notes") or ""))
    except Exception as e:
        packet_ok = False
        packet_error = str(e)
        issues.append({"code": "invalid_packet_request", "severity": "high", "source": "dispute_packet_builder"})

    return {
        "schema_version": "1.0",
        "ok": len(issues) == 0,
        "packet_request_ok": packet_ok,
        "packet_request_error": packet_error,
        "issue_count": len(issues),
        "issues": issues,
        "next_actions": [i["code"] for i in issues],
    }
