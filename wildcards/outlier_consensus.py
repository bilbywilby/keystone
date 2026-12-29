"""#15: Multi-method outlier consensus (MAD + IQR + P95) using Decimal (stdlib-only).

A value is flagged only when at least two of three methods agree, so extreme
outliers cannot easily stretch one parametric threshold to hide anomalies.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict, List, Sequence

from .pricing_explain import _to_decimal

__all__ = ["MAD_SCALE", "MAD_THRESHOLD", "IQR_MULTIPLIER", "MIN_VOTES", "consensus_vote", "batch_consensus", "format_consensus"]

MAD_SCALE = Decimal("1.4826")
MAD_THRESHOLD = Decimal("3")
IQR_MULTIPLIER = Decimal("1.5")
MIN_VOTES = 2


def _median(sorted_vals: Sequence[Decimal]) -> Decimal:
    n = len(sorted_vals)
    if n == 0:
        return Decimal("0")
    if n % 2:
        return sorted_vals[n // 2]
    return (sorted_vals[n // 2 - 1] + sorted_vals[n // 2]) / 2


def _quantile(sorted_vals: Sequence[Decimal], q: Decimal) -> Decimal:
    n = len(sorted_vals)
    if n == 0:
        return Decimal("0")
    if n == 1:
        return sorted_vals[0]
    idx = int(q * (n - 1))
    idx = max(0, min(n - 1, idx))
    return sorted_vals[idx]


def consensus_vote(value: Any, peers: Sequence[Any]) -> Dict[str, object]:
    """Vote whether value is an outlier relative to peer values.

    Returns {"value": Decimal, "flags": {"mad","iqr","p95"}, "votes": int,
    "flagged": bool}. Empty peers yield votes=0 and flagged=False.
    Values are parsed with the same finite-Decimal rules as pricing_explain.
    """
    v = _to_decimal(value, "value")
    nums: List[Decimal] = sorted(_to_decimal(p, "peer") for p in peers)
    if not nums:
        return {"value": v, "flags": {"mad": False, "iqr": False, "p95": False}, "votes": 0, "flagged": False}

    med = _median(nums)
    deviations = sorted(abs(x - med) for x in nums)
    mad = _median(deviations)
    if mad > 0:
        mad_flag = abs(v - med) > MAD_THRESHOLD * MAD_SCALE * mad
    else:
        mad_flag = v != med

    q1 = _quantile(nums, Decimal("0.25"))
    q3 = _quantile(nums, Decimal("0.75"))
    iqr = q3 - q1
    if iqr > 0:
        iqr_flag = v < q1 - IQR_MULTIPLIER * iqr or v > q3 + IQR_MULTIPLIER * iqr
    else:
        iqr_flag = v != med

    p95 = _quantile(nums, Decimal("0.95"))
    p95_flag = v > p95

    flags = {"mad": bool(mad_flag), "iqr": bool(iqr_flag), "p95": bool(p95_flag)}
    votes = sum(1 for f in flags.values() if f)
    flagged = votes >= MIN_VOTES
    return {
        "value": v,
        "flags": flags,
        "votes": votes,
        "flagged": flagged,
        "summary": format_consensus({"flagged": flagged, "votes": votes, "flags": flags, "value": v}),
    }


def batch_consensus(values: Sequence[Any]) -> Dict[str, object]:
    """Evaluate each value against all other values in the batch."""
    parsed = [_to_decimal(v, "value") for v in values]
    results = []
    for i, v in enumerate(parsed):
        peers = parsed[:i] + parsed[i + 1:]
        results.append(consensus_vote(v, peers))
    flagged = [i for i, r in enumerate(results) if r["flagged"]]
    return {
        "count": len(parsed),
        "flagged_indices": flagged,
        "results": results,
        "summary": f"{len(flagged)} of {len(parsed)} value(s) flagged by >= {MIN_VOTES} methods.",
    }


def format_consensus(result: Dict[str, object]) -> str:
    """Format a consensus result as a one-line human-readable summary."""
    flags = result.get("flags") or {}
    parts = [name.upper() for name, hit in flags.items() if hit]
    method_text = ", ".join(parts) if parts else "none"
    state = "FLAGGED" if result.get("flagged") else "OK"
    return f"{state}: votes={result.get('votes', 0)} methods={method_text} value={result.get('value')}"
