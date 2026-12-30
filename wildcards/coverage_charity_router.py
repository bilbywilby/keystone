"""Route direct-pay cases to 501(r)/charity/coverage screening paths (stdlib-only)."""
from __future__ import annotations

from typing import Any, Dict, List

from .section_501r_gate import evaluate_501r_gate
from .fap_eligibility_preflight import check_fap_preflight


def route_coverage_charity(
    *,
    section_501r: Dict[str, Any] | None = None,
    fap_profile: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    gate = evaluate_501r_gate(section_501r or {}) if section_501r is not None else None
    fap = check_fap_preflight(**(fap_profile or {})) if fap_profile is not None else None
    route = "SELF_PAY_NEGOTIATION"
    next_steps: List[str] = []
    if gate and gate.get("gate_status") in {"HOLD_ECA_AND_DEMAND_FAP", "REVIEW_REQUIRED"}:
        route = "501R_FAP_HOLD"
        next_steps.extend(gate.get("next_steps") or [])
    if fap and (fap.get("issues") or fap.get("next_steps")) and not fap.get("ok", False):
        route = "FAP_SCREENING" if route == "SELF_PAY_NEGOTIATION" else route
        next_steps.extend(fap.get("next_steps") or [])
    if fap and fap.get("next_steps"):
        next_steps.extend(fap.get("next_steps") or [])
    if not next_steps:
        next_steps.append("Proceed with itemized-bill/MRF/GFE dispute review and prompt-pay or settlement negotiation.")
    # dedupe
    seen=set(); deduped=[]
    for s in next_steps:
        if s not in seen: seen.add(s); deduped.append(s)
    return {
        "engine": "coverage_charity_router",
        "route": route,
        "section_501r_gate": gate,
        "fap_preflight": fap,
        "next_steps": deduped,
        "disclaimer": "Informational routing only. Verify hospital policy, eligibility, and coverage options before action.",
    }
