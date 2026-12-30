"""Cash-price / charity / 501(r) / FAP triage (stdlib-only)."""
from __future__ import annotations

from typing import Any, Dict, List


def triage_relief(*, billed_cents: int = 0, cash_benchmark_cents: int | None = None, is_nonprofit_hospital: bool = False, fpl_percent: int | None = None, has_collections: bool = False) -> Dict[str, Any]:
    tracks: List[str] = []
    checklist: List[str] = []
    if cash_benchmark_cents is not None and billed_cents > cash_benchmark_cents:
        tracks.append("CASH_PRICE_NEGOTIATION")
        checklist.append("Request written cash/self-pay rate and ask to reprice to benchmark/cash rate.")
    if is_nonprofit_hospital:
        tracks.append("SECTION_501R_FAP")
        checklist.append("Request FAP, AGB limits, and application; ask about extraordinary collection action pause.")
        if fpl_percent is not None and fpl_percent <= 300:
            tracks.append("CHARITY_CARE_SCREEN")
            checklist.append("Screen for charity care/discount based on income/FPL and household size.")
    if has_collections:
        tracks.append("COLLECTIONS_VALIDATION")
        checklist.append("Send debt validation/dispute request and preserve timeline evidence.")
    if not tracks:
        tracks.append("STANDARD_AUDIT")
        checklist.append("Request itemized bill and verify coding/rates before payment.")
    return {"engine": "relief_triage", "tracks": tracks, "checklist": checklist,
            "summary": f"Recommended tracks: {', '.join(tracks)}.",
            "next_steps": checklist,
            "disclaimer": "Informational only. Verify eligibility, deadlines, and local policy requirements."}
