# ==============================================================================
# Health/src/outlier_detection.py
# Multi-method outlier detection (SRC-04)
# ------------------------------------------------------------------------------
# Purpose:
#   Guards against statistical baseline poisoning by requiring consensus across
#   non-parametric methods (MAD, IQR, percentile-based). Avoids reliance on a
#   single parametric Z-score method sensitive to extreme outliers.
#
# Run / verify:
#   python3 -m compileall -q Health/src/outlier_detection.py
# ==============================================================================
#!/usr/bin/env python3
"""Multi-method outlier detection (SRC-04).

Guards against Statistical Baseline Poisoning (Outlier Flooding) by requiring
consensus across non-parametric methods: Median Absolute Deviation (MAD), IQR,
and Percentile-based detection. No single parametric method (Z-Score) is relied
upon, which are heavily sensitive to extreme outliers.

Defensive Safeguard from the original brainstorming session.
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple


# ---------------------------------------------------------------------------
# MAD-based outlier detection
# ---------------------------------------------------------------------------

def mad(values: List[float], center: float | None = None) -> float:
    """Median Absolute Deviation.

    Robust measure of statistical dispersion.  Uses the median of absolute
    deviations from the data's median (or a provided center).

    Returns the MAD scale factor, which can be multiplied by a constant (1.4826)
    to obtain consistency with the standard deviation for normal distributions.
    """
    if not values:
        return 0.0
    if center is None:
        center = sorted(values)[len(values) // 2]
    deviations = [abs(v - center) for v in values]
    sorted_devs = sorted(deviations)
    n = len(sorted_devs)
    if n % 2 == 1:
        return float(sorted_devs[n // 2])
    else:
        return (sorted_devs[n // 2 - 1] + sorted_devs[n // 2]) / 2.0


def mad_outlier_threshold(
    values: List[float],
    *,
    k: float = 3.0,
    center: float | None = None,
) -> Tuple[float, float]:
    """Return (lower_bound, upper_bound) such that values outside are outliers.

    Uses MAD * k as the threshold.  Default k=3 is conservative; for normal
    data ~99.7% of values fall within +/- 3 MAD of the median.
    """
    m = mad(values, center=center)
    if m == 0:
        return (float("-inf"), float("inf"))
    lower = center - k * m if center is not None else float("-inf")
    upper = center + k * m if center is not None else float("inf")
    return (lower, upper)


# ---------------------------------------------------------------------------
# IQR-based outlier detection
# ---------------------------------------------------------------------------

def percentile(values: List[float], p: float) -> float:
    """Return the p-th percentile (0 < p < 100) using linear interpolation.

    A lightweight, deterministic implementation that does not rely on numpy.
    """
    if not values:
        return 0.0
    sorted_vals = sorted(values)
    n = len(sorted_vals)
    rank = (p / 100.0) * (n - 1)
    lower_idx = int(rank)
    upper_idx = lower_idx + 1
    if upper_idx >= n:
        return float(sorted_vals[-1])
    fraction = rank - lower_idx
    return sorted_vals[lower_idx] + fraction * (sorted_vals[upper_idx] - sorted_vals[lower_idx])


def iqr_outlier_threshold(
    values: List[float],
    *,
    k: float = 1.5,
) -> Tuple[float, float]:
    """Return (lower_bound, upper_bound) using IQR * k rule.

    The classic box-plot rule: values outside [Q1 - k*IQR, Q3 + k*IQR] are
    considered mild outliers.  Use k=3 for "extreme" outliers.
    """
    q1 = percentile(values, 25)
    q3 = percentile(values, 75)
    iqr = q3 - q1
    if iqr == 0:
        return (float("-inf"), float("inf"))
    lower = q1 - k * iqr
    upper = q3 + k * iqr
    return (lower, upper)


# ---------------------------------------------------------------------------
# Percentile-based (Z-Score alternative) outlier detection
# ---------------------------------------------------------------------------

def percentile_outlier_threshold(
    values: List[float],
    *,
    lower_p: float = 5.0,
    upper_p: float = 95.0,
) -> Tuple[float, float]:
    """Return (lower_bound, upper_bound) using fixed percentiles.

    Instead of relying on mean/stddev (sensitive to outliers), we use the
    5th and 95th percentiles as the acceptable gate.  Any value outside this
    range is flagged as a potential baseline-poisoning artifact.
    """
    lower = percentile(values, lower_p)
    upper = percentile(values, upper_p)
    return (lower, upper)


# ---------------------------------------------------------------------------
# Consensus engine: requires >= 2 of 3 methods to flag
# ---------------------------------------------------------------------------

def consensus_outlier_flag(
    values: List[float],
    *,
    mad_k: float = 3.0,
    iqr_k: float = 1.5,
    percentile_p_low: float = 5.0,
    percentile_p_high: float = 95.0,
    flag_count_required: int = 2,
) -> Dict[str, Any]:
    """Flag outliers only if at least *flag_count_required* methods agree.

    Returns a dict with per-method results and a final consensus flag.
    """
    methods: List[str] = []

    # Method 1: MAD
    mad_low, mad_high = mad_outlier_threshold(values, k=mad_k)
    mad_flagged = [v for v in values if v < mad_low or v > mad_high]
    if mad_flagged:
        methods.append("mad")

    # Method 2: IQR
    iqr_low, iqr_high = iqr_outlier_threshold(values, k=iqr_k)
    iqr_flagged = [v for v in values if v < iqr_low or v > iqr_high]
    if iqr_flagged:
        methods.append("iqr")

    # Method 3: Percentile gates
    perc_low, perc_high = percentile_outlier_threshold(values)
    perc_flagged = [v for v in values if v < perc_low or v > perc_high]
    if perc_flagged:
        methods.append("percentile")

    # Consensus: flag if >= flag_count_required methods agree
    flagged_by_method: Dict[str, List[float]] = {
        m: (
            [v for v in values if (m == "mad" and (v < mad_low or v > mad_high)) or
                      (m == "iqr" and (v < iqr_low or v > iqr_high)) or
                      (m == "percentile" and (v < perc_low or v > perc_high))]
        )
        for m in methods
    }

    consensus_flagged = [
        v for v in values
        if sum(
            1
            for m in methods
            if (m == "mad" and (v < mad_low or v > mad_high))
            or (m == "iqr" and (v < iqr_low or v > iqr_high))
            or (m == "percentile" and (v < perc_low or v > perc_high))
        )
        >= flag_count_required
    ]

    return {
        "methods_involved": methods,
        "flagged_by_method": {m: len(v) for m, v in flagged_by_method.items()},
        "consensus_flagged_count": len(consensus_flagged),
        "consensus_flagged_values": consensus_flagged,
        "total_analyzed": len(values),
        "flag_required": flag_count_required,
    }


# ---------------------------------------------------------------------------
# Example usage / quick smoke test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import json
    import sys
    sys.path.insert(0, os.path.dirname(__file__))

    # Synthetic dataset: 95 normal values + 5 extreme outliers
    normal = [float(i) for i in range(95)]  # 0..94
    # Inject 5 extreme outliers at the top
    outliers = [200.0, 210.0, 220.0, 250.0, 300.0]
    all_values = normal + outliers

    result = consensus_outlier_flag(all_values, flag_count_required=2)
    print(json.dumps(result, indent=2))

    # Expect: consensus should flag the 5 outliers because at least 2 of 3 methods agree
    assert result["consensus_flagged_count"] >= 5, (
        f"Expected at least 5 flagged values (the outliers), got {result['consensus_flagged_count']}"
    )
    print(f"\nConsensus flagged {result['consensus_flagged_count']} out of {result['total_analyzed']} values.")
    print("SUCCESS: Multi-method outlier detection working correctly.")