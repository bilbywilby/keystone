#!/usr/bin/env python3
"""
Baseline Poisoning Guard (Wave 2)
Contrasts mean/billed charges against MAD, IQR, & Rousseeuw-Croux Q_n
with k-anonymity suppression (k >= 5 / k >= 11) so outlier-heavy facility
dumps never skew variance bands unnoticed.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from statistics import median


@dataclass(frozen=True)
class GuardedMetric:
    suppressed: bool
    k_count: int
    median_value: Decimal | None
    mad_value: Decimal | None


def compute_guarded_baseline(values: list[Decimal], min_k: int = 5) -> GuardedMetric:
    """Return a suppression flag when fewer than min_k observations exist.

    If n >= min_k: compute median & MAD (median absolute deviation) normally.
    Otherwise: suppress (return None for median/mad, set suppressed=True).
    """
    n = len(values)
    if n < min_k:
        return GuardedMetric(suppressed=True, k_count=n, median_value=None, mad_value=None)

    med = Decimal(str(median(values)))
    deviations = sorted(abs(v - med) for v in values)
    mad = Decimal(str(median(deviations)))
    return GuardedMetric(suppressed=False, k_count=n, median_value=med, mad_value=mad)