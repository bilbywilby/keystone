"""Collector-handoff / dunning freeze guard (stdlib-only, deterministic)."""
from __future__ import annotations

from typing import Any, Dict, List


def evaluate_collector_freeze_guard(
    *,
    account_status: str = "",
    collector_contacted: bool = False,
    written_validation_requested: bool = False,
    disputed_in_writing: bool = False,
    last_notice_date: str | None = None,
    days_since_notice: int | None = None,
) -> Dict[str, Any]:
    status = str(account_status or "").strip().lower()
    flags: List[str] = []
    next_steps: List[str] = []

    is_collections = status in {"collections", "dunning", "collections_notice", "collector", "placed_with_collector"} or bool(collector_contacted)
    if is_collections:
        flags.append("COLLECTIONS_HANDOFF_RISK")
        if not written_validation_requested:
            next_steps.append("Send a written debt-validation request and preserve delivery proof (do not rely on phone calls).")
        if not disputed_in_writing:
            next_steps.append("Dispute inaccurate charges in writing and request itemized bill/coding/contract basis.")
        next_steps.append("Do not make partial payment or agree to a plan before written terms confirm no waiver of disputes/credit reporting status.")
    if written_validation_requested and not disputed_in_writing:
        flags.append("VALIDATION_REQUESTED_DISPUTE_PENDING")
    if disputed_in_writing:
        flags.append("DISPUTE_IN_WRITING")

    if not next_steps:
        next_steps.append("No collections handoff signal provided; keep itemized bill/GFE/MRF evidence and dispute in writing before paying.")

    return {
        "engine": "collector_freeze_guard",
        "account_status": status or "unknown",
        "collections_signal": bool(is_collections),
        "flags": flags,
        "next_steps": next_steps,
        "disclaimer": "Informational only. Verify FDCPA/Reg F/state-law deadlines and rights for your situation.",
    }
