"""Deterministic NCCI unbundling + duplicate stripper composer (stdlib-only)."""
from __future__ import annotations

from typing import Any, Dict, List

from .ncci_unbundling_engine import evaluate_direct_bill_ncci
from .duplicate_line_detector import detect_duplicate_lines


def strip_unbundling_and_duplicates(*, payload: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValueError("payload must be an object")
    ncci = evaluate_direct_bill_ncci(payload)
    dup = detect_duplicate_lines(lines=list(payload.get("lines") or []))
    next_steps = []
    next_steps.extend(ncci.get("next_steps") or [])
    if dup.get("duplicate_count"):
        next_steps.append("Remove/contest duplicate line items and request corrected itemized bill.")
    return {"engine": "unbundling_stripper", "ncci": ncci, "duplicates": dup, "next_steps": next_steps, "disclaimer": "Informational only. Verify coding/modifiers/documentation."}
