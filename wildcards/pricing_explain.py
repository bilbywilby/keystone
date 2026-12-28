"""#6: Decimal ROUND_HALF_UP FMV variance and MAD/IQR/P95 consensus outlier votes."""
from decimal import Decimal, ROUND_HALF_UP
from statistics import median
from typing import Dict, List

def money(val: str) -> Decimal:
    return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

def _percentile(sorted_vals: List[Decimal], pct: float) -> Decimal:
    idx = (len(sorted_vals) - 1) * pct
    lo = int(idx)
    hi = min(lo + 1, len(sorted_vals) - 1)
    frac = Decimal(str(idx - lo))
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * frac

def outlier_proof(claim_billed: str, peer_billed: List[str]) -> Dict[str, object]:
    target = money(claim_billed)
    peers = sorted(money(p) for p in peer_billed)
    med = median(peers)
    abs_devs = sorted(abs(p - med) for p in peers)
    mad = median(abs_devs) or Decimal("0.01")
    mad_vote = abs(target - med) > (Decimal("3.5") * mad)

    q1 = _percentile(peers, 0.25)
    q3 = _percentile(peers, 0.75)
    iqr = q3 - q1
    upper_fence = q3 + Decimal("1.5") * iqr
    iqr_vote = target > upper_fence

    p95 = _percentile(peers, 0.95)
    p95_vote = target > p95

    votes = int(mad_vote) + int(iqr_vote) + int(p95_vote)
    return {
        "target": str(target),
        "median": str(med),
        "upper_fence_iqr": str(upper_fence.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
        "p95": str(p95.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
        "votes": {"mad": mad_vote, "iqr": iqr_vote, "p95": p95_vote},
        "flagged_consensus": votes >= 2,
    }
