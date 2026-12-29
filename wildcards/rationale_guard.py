"""#14: Denial rationale integrity + zero-payment guard (stdlib-only).

Guards against two dark patterns:
- vague placeholder denial reasons that technically satisfy "a reason exists"
- allowed > 0 with paid == 0 and no formal denial code (PA_ZERO_PAYMENT)
"""
from __future__ import annotations

import math
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List

__all__ = [
    "VAGUE_TOKENS",
    "MIN_RATIONALE_LEN",
    "rationale_status",
    "audit_rationale",
    "format_audit",
]

VAGUE_TOKENS = frozenset({
    "OTHER",
    "N/A",
    "NA",
    "MISCELLANEOUS",
    "UNKNOWN",
    "NONE",
    "TBD",
    "MISC",
    "-",
    "NIL",
})

MIN_RATIONALE_LEN = 6  # must be strictly greater than 5 chars


def _parse_amount(value: Any, field: str) -> Decimal:
    if isinstance(value, bool):
        raise ValueError(f"{field} must not be a bool")
    try:
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError(f"{field} must be finite")
        d = Decimal(str(value if value is not None else "0"))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{field} is not a valid decimal: {value!r}") from exc
    if not d.is_finite():
        raise ValueError(f"{field} must be finite")
    return d


def rationale_status(reason: Any) -> str:
    """Classify a denial rationale: OK, MISSING, VAGUE_PLACEHOLDER, or TOO_SHORT."""
    if reason is None:
        return "MISSING"
    text = str(reason).strip()
    if not text:
        return "MISSING"
    if text.upper() in VAGUE_TOKENS:
        return "VAGUE_PLACEHOLDER"
    if len(text) <= MIN_RATIONALE_LEN:
        return "TOO_SHORT"
    return "OK"


def audit_rationale(claim: Dict[str, Any]) -> Dict[str, object]:
    """Audit one claim dict for rationale and zero-payment dark patterns.

    Returns {"ok": bool, "flags": [...], "rationale_status": str, "summary": str}.
    Raises ValueError on malformed/non-finite amounts (fail-closed).
    """
    if not isinstance(claim, dict):
        raise ValueError(f"claim must be a dict, got {type(claim)!r}")
    allowed_raw = claim.get("allowed_amount", claim.get("allowed", 0))
    paid_raw = claim.get("paid_amount", claim.get("paid", 0))
    allowed = _parse_amount(allowed_raw, "allowed_amount")
    paid = _parse_amount(paid_raw, "paid_amount")
    if allowed < 0 or paid < 0:
        raise ValueError("amounts must be non-negative")

    denial_code = claim.get("denial_code")
    has_denial_code = isinstance(denial_code, str) and bool(denial_code.strip())

    flags: List[str] = []
    status = rationale_status(claim.get("denial_reason"))
    if status != "OK":
        if status == "MISSING":
            flags.append("MISSING_RATIONALE")
        elif status == "VAGUE_PLACEHOLDER":
            flags.append("VAGUE_RATIONALE")
        else:
            flags.append("SHORT_RATIONALE")

    zero_payment = allowed > 0 and paid == 0
    if zero_payment and not has_denial_code:
        flags.append("PA_ZERO_PAYMENT")

    result = {"ok": not flags, "flags": flags, "rationale_status": status}
    result["summary"] = format_audit(result)
    return result


def format_audit(result: Dict[str, object]) -> str:
    """Format an audit result as a one-line human-readable summary."""
    if result.get("ok"):
        return "OK: rationale present and no zero-payment ambiguity."
    flags = result.get("flags") or []
    return "FLAGGED: " + "; ".join(str(f) for f in flags)
