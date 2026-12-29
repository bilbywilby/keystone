"""#M3-6: Deterministic billed/allowed/paid variance checks (integer cents)."""
from __future__ import annotations

from typing import Any, Dict, List, Optional


def _to_cents(value: object, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field} must be integer cents")
    if value < 0:
        raise ValueError(f"{field} must be >= 0")
    return value


def analyze_amounts(billed_cents: object, allowed_cents: object, paid_cents: object, expected_allowed_cents: Optional[int] = None) -> Dict[str, Any]:
    """Compare money lines and return integrity/variance flags.

    Enforces paid <= allowed <= billed when values are present.
    """
    billed = _to_cents(billed_cents, "billed_cents")
    allowed = _to_cents(allowed_cents, "allowed_cents")
    paid = _to_cents(paid_cents, "paid_cents")

    errors: List[str] = []
    if paid > allowed:
        errors.append("paid_exceeds_allowed")
    if allowed > billed:
        errors.append("allowed_exceeds_billed")
    if paid > billed:
        errors.append("paid_exceeds_billed")

    patient_responsibility = max(allowed - paid, 0)
    discount_cents = max(billed - allowed, 0)
    variance: Optional[Dict[str, Any]] = None
    if expected_allowed_cents is not None:
        expected = _to_cents(expected_allowed_cents, "expected_allowed_cents")
        delta = allowed - expected
        pct = None if expected == 0 else round((delta / expected) * 100, 2)
        variance = {
            "expected_cents": expected,
            "actual_cents": allowed,
            "delta_cents": delta,
            "pct": pct,
            "status": "ok" if delta == 0 else ("over_expected" if delta > 0 else "under_expected"),
        }

    return {
        "schema_version": "1.1",
        "money": {
            "billed_cents": billed,
            "allowed_cents": allowed,
            "paid_cents": paid,
            "patient_responsibility_cents": patient_responsibility,
            "discount_cents": discount_cents,
        },
        "integrity_ok": len(errors) == 0,
        "errors": errors,
        "variance": variance,
    }


def analyze_line_items(items: List[Dict[str, Any]], expected_allowed_cents: Optional[int] = None) -> Dict[str, Any]:
    """Aggregate line items (integer cents) then analyze totals."""
    if not isinstance(items, list) or not items:
        raise ValueError("items must be a non-empty list")
    totals = {"billed_cents": 0, "allowed_cents": 0, "paid_cents": 0}
    normalized = []
    for idx, item in enumerate(items):
        if not isinstance(item, dict):
            raise ValueError(f"item {idx} must be a dict")
        row = {
            "line_id": str(item.get("line_id") or idx + 1),
            "description": str(item.get("description") or ""),
            "billed_cents": _to_cents(item.get("billed_cents"), f"items[{idx}].billed_cents"),
            "allowed_cents": _to_cents(item.get("allowed_cents"), f"items[{idx}].allowed_cents"),
            "paid_cents": _to_cents(item.get("paid_cents"), f"items[{idx}].paid_cents"),
        }
        for k in totals:
            totals[k] += row[k]
        normalized.append(row)
    summary = analyze_amounts(totals["billed_cents"], totals["allowed_cents"], totals["paid_cents"], expected_allowed_cents=expected_allowed_cents)
    summary["line_items"] = normalized
    summary["line_count"] = len(normalized)
    return summary
