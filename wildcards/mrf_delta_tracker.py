"""Hospital MRF (Machine-Readable File) delta tracker (stdlib-only).

Compares periodic hospital price-transparency MRF snapshot rows against a cached
MPFS/Fair-Market-Value baseline for the same CPT/ZIP cluster. Surfaces top
cash-vs-negotiated spread anomalies so a patient can cite a hospital's own
published cash price during balance-billing disputes.

No network. Deterministic. Integer cents.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple


def _i(v: Any, field: str) -> int:
    if isinstance(v, bool) or not isinstance(v, int):
        raise TypeError(f"{field} must be int")
    return int(v)


def _s(v: Any) -> str:
    return str(v or "").strip()


def _key(code: Any, zip_code: Any) -> Tuple[str, str]:
    return (_s(code).upper(), _s(zip_code))


def _pct(numer: int, denom: int) -> Optional[str]:
    if denom == 0:
        return None
    # return as decimal string with 2 places, deterministic
    return f"{(numer * 10000 // denom) / 100:.2f}"


def diff_mrf_snapshots(
    *,
    baseline_rates: List[Dict[str, Any]],
    current_snapshot: List[Dict[str, Any]],
    previous_snapshot: Optional[List[Dict[str, Any]]] = None,
    top_n: int = 25,
) -> Dict[str, Any]:
    """Diff current MRF snapshot vs baseline (and optionally previous snapshot).

    baseline_rates rows: {code, zip, fmv_cents, source?, source_date?}
    snapshot rows: {code, zip, hospital?, snapshot_date?, gross_cents?, cash_cents?, negotiated_cents_min?, negotiated_cents_max?, payer?}
    """
    if top_n < 0:
        raise ValueError("top_n must be >= 0")

    baseline: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for row in baseline_rates or []:
        if not isinstance(row, dict):
            continue
        k = _key(row.get("code"), row.get("zip"))
        if not k[0]:
            continue
        baseline[k] = row

    prev: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for row in (previous_snapshot or []):
        if not isinstance(row, dict):
            continue
        k = _key(row.get("code"), row.get("zip"))
        if not k[0]:
            continue
        prev[k] = row

    anomalies: List[Dict[str, Any]] = []
    missing_baseline = 0
    for row in current_snapshot or []:
        if not isinstance(row, dict):
            continue
        code, z = _key(row.get("code"), row.get("zip"))
        if not code:
            continue
        gross = _i(row.get("gross_cents", 0), "gross_cents")
        cash = _i(row.get("cash_cents", 0), "cash_cents")
        neg_min = row.get("negotiated_cents_min")
        neg_max = row.get("negotiated_cents_max")
        neg_min_i = _i(neg_min, "negotiated_cents_min") if neg_min is not None else None
        neg_max_i = _i(neg_max, "negotiated_cents_max") if neg_max is not None else None
        b = baseline.get((code, z))
        fmv = _i(b.get("fmv_cents", 0), "fmv_cents") if b else None
        if b is None:
            missing_baseline += 1

        # cash vs negotiated spread (positive means cash is lower than negotiated min - anomaly favoring cash)
        cash_vs_neg_min_spread = (neg_min_i - cash) if (neg_min_i is not None) else None
        # negotiated max vs cash spread
        neg_max_vs_cash_spread = (neg_max_i - cash) if (neg_max_i is not None) else None
        # gross vs cash spread
        gross_vs_cash_spread = (gross - cash) if (gross > 0 and cash >= 0) else None
        # cash vs FMV
        cash_vs_fmv = (cash - fmv) if (fmv is not None) else None

        prev_row = prev.get((code, z))
        prev_cash = _i(prev_row.get("cash_cents", 0), "cash_cents") if prev_row else None
        delta_cash_vs_prev = (cash - prev_cash) if prev_cash is not None else None

        # anomaly score: prioritize cases where patient could cite cash price lower than negotiated or FMV
        score = 0
        reasons: List[str] = []
        if cash_vs_neg_min_spread is not None and cash_vs_neg_min_spread > 0:
            score += cash_vs_neg_min_spread
            reasons.append("CASH_BELOW_NEGOTIATED_MIN")
        if cash_vs_fmv is not None and cash_vs_fmv < 0:
            score += abs(cash_vs_fmv)
            reasons.append("CASH_BELOW_FMV")
        if gross_vs_cash_spread is not None and gross > 0 and cash * 5 < gross:
            # gross more than 5x cash
            score += (gross_vs_cash_spread // 10)
            reasons.append("GROSS_FAR_ABOVE_CASH")
        if neg_max_vs_cash_spread is not None and neg_max_vs_cash_spread > 0:
            score += neg_max_vs_cash_spread // 5
            if "CASH_BELOW_NEGOTIATED_MAX" not in reasons:
                reasons.append("CASH_BELOW_NEGOTIATED_MAX")

        anomalies.append({
            "code": code,
            "zip": z,
            "hospital": _s(row.get("hospital")),
            "snapshot_date": _s(row.get("snapshot_date")),
            "gross_cents": gross,
            "cash_cents": cash,
            "negotiated_cents_min": neg_min_i,
            "negotiated_cents_max": neg_max_i,
            "fmv_cents": fmv,
            "cash_vs_negotiated_min_spread_cents": cash_vs_neg_min_spread,
            "cash_vs_fmv_cents": cash_vs_fmv,
            "gross_vs_cash_spread_cents": gross_vs_cash_spread,
            "delta_cash_vs_prev_cents": delta_cash_vs_prev,
            "cash_to_negotiated_min_pct": _pct(cash, neg_min_i) if neg_min_i else None,
            "anomaly_score_cents": score,
            "reasons": reasons,
            "cite_cash_price": bool(cash_vs_neg_min_spread is not None and cash_vs_neg_min_spread > 0),
        })

    anomalies_sorted = sorted(
        anomalies,
        key=lambda a: (-int(a.get("anomaly_score_cents") or 0), a.get("code") or "", a.get("zip") or "", a.get("hospital") or ""),
    )
    top = anomalies_sorted[:top_n] if top_n else []

    return {
        "snapshot_row_count": len(anomalies),
        "baseline_row_count": len(baseline),
        "missing_baseline_count": missing_baseline,
        "anomaly_count": len([a for a in anomalies if a["reasons"]]),
        "top_anomalies": top,
        "disclaimer": "Informational only, not legal advice. Verify MRF source/date, payer contract terms, and applicable protections before acting.",
    }
