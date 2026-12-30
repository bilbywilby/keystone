"""Statute-aware packet router (stdlib-only)."""
from __future__ import annotations

from typing import Any, Dict, List


def route_statute_packet(*, facility_type: str = "", nonprofit_501c3: bool | None = None, has_gfe: bool = False, has_collections: bool = False, state: str = "PA") -> Dict[str, Any]:
    ft = str(facility_type or "").strip().lower()
    st = str(state or "").strip().upper() or "PA"
    includes: List[Dict[str, str]] = []
    if has_gfe:
        includes.append({"id": "NSA_GFE_PPDR", "cite": "45 CFR 149.610/149.620", "reason": "GFE/self-pay drift or PPDR eligibility"})
    if nonprofit_501c3 is True or ft in {"hospital", "nonprofit_hospital"}:
        includes.append({"id": "501R_FAP", "cite": "26 U.S.C. § 501(r)", "reason": "Nonprofit hospital FAP/AGB/ECA protections"})
    if has_collections:
        includes.append({"id": "FDCPA_VALIDATION", "cite": "15 U.S.C. § 1692g / Reg F", "reason": "Collections/debt validation"})
    includes.append({"id": "ITEMIZED_BILL_REQUEST", "cite": "state/common practice", "reason": "Request itemized bill/coding support"})
    next_steps = [f"Include {i['id']} ({i['cite']}) in packet." for i in includes]
    return {"engine": "statute_packet_router", "state": st, "facility_type": ft, "includes": includes, "next_steps": next_steps, "disclaimer": "Informational only. Verify applicability before sending."}
