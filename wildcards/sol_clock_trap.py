"""#1: Clock-anchor drift evaluator for appeal records (stdlib-only)."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any, List


def _parse_date(value: Any) -> date:
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        raise ValueError(f"expected ISO date string, got {type(value)!r}")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"invalid ISO date: {value!r}") from exc


def appeal_family(record: dict) -> str:
    """Return "PA" for PA-family appeals (PA, PA_*, default) and "MEDICARE" otherwise."""
    kind = str(record.get("appeal_kind") or "PA")
    return "PA" if kind.startswith("PA") else "MEDICARE"


def clock_anchor(record: dict) -> dict:
    """Evaluate the deadline clock anchor for one appeal record.

    PA-family appeals run from the written notice date (NOTICE_DATE).
    Medicare-family appeals run from the receipt date (RECEIPT_DATE_PRESUMED_5D),
    presumed 5 days after the notice date when no receipt date is supplied.

    Returns {"claim_id", "clock", "anchor", "drift", "reason"}.
    Raises ValueError on invalid/missing required dates (fail-closed).
    """
    claim_id = record.get("claim_id", "")
    notice_raw = record.get("notice_date")
    receipt_raw = record.get("receipt_date")
    if appeal_family(record) == "PA":
        if notice_raw is None:
            raise ValueError(f"claim {claim_id!r}: PA appeal requires notice_date")
        anchor = _parse_date(notice_raw)
        return {
            "claim_id": claim_id,
            "clock": "notice",
            "anchor": anchor.isoformat(),
            "drift": False,
            "reason": None,
        }
    # Medicare-family (Original Medicare / MA): receipt anchor
    if receipt_raw is not None:
        anchor = _parse_date(receipt_raw)
    elif notice_raw is not None:
        anchor = _parse_date(notice_raw) + timedelta(days=5)
    else:
        raise ValueError(f"claim {claim_id!r}: Medicare appeal requires receipt_date or notice_date (presumed +5d)")
    drift = False
    reason = None
    if notice_raw is not None and receipt_raw is not None:
        notice = _parse_date(notice_raw)
        receipt = _parse_date(receipt_raw)
        gap = (receipt - notice).days
        if gap != 5:
            drift = True
            reason = f"receipt_date is {gap} days after notice_date (presumed gap is 5)"
    return {
        "claim_id": claim_id,
        "clock": "receipt",
        "anchor": anchor.isoformat(),
        "drift": drift,
        "reason": reason,
    }


def clock_divergences(records: List[dict]) -> List[dict]:
    """Apply clock_anchor to each record; returns a list of results."""
    return [clock_anchor(r) for r in records]
