"""De-identified, k-anonymity-gated outcome/rate evidence library (stdlib-only)."""
from __future__ import annotations

from collections import defaultdict
from typing import Any, Dict, List


def aggregate_outcomes(rows: List[Dict[str, Any]], *, min_k: int = 5) -> Dict[str, Any]:
    if not isinstance(min_k, int) or min_k < 2:
        raise ValueError("min_k must be int >= 2")
    buckets: Dict[tuple, List[int]] = defaultdict(list)
    rejected = 0
    for row in rows or []:
        if not isinstance(row, dict):
            rejected += 1; continue
        code = str(row.get("code") or row.get("cpt") or "").strip().upper()
        geo = str(row.get("geo_prefix") or row.get("geo") or row.get("state") or "").strip().upper()[:3]
        delta = row.get("settled_delta_cents", row.get("delta_cents"))
        if not code or not geo or isinstance(delta, bool) or not isinstance(delta, int):
            rejected += 1; continue
        buckets[(code, geo)].append(int(delta))
    published = []
    suppressed = 0
    for (code, geo), vals in sorted(buckets.items()):
        if len(vals) < min_k:
            suppressed += 1
            continue
        sv = sorted(vals)
        published.append({"code": code, "geo_prefix": geo, "k": len(vals),
                          "median_delta_cents": sv[len(sv)//2],
                          "min_delta_cents": sv[0], "max_delta_cents": sv[-1]})
    return {"engine": "outcome_library", "min_k": min_k, "published_count": len(published), "suppressed_count": suppressed,
            "rejected_count": rejected, "aggregates": published,
            "summary": f"Published {len(published)} aggregate(s); suppressed {suppressed} small bucket(s) (k<{min_k}).",
            "next_steps": ["Use only published aggregates for benchmark/counter-offer ranges.", "Never store names, DOB, SSN, or full account IDs."],
            "disclaimer": "Informational only. De-identified aggregates are not legal/actuarial advice."}
