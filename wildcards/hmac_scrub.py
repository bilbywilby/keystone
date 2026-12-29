"""Deterministic HMAC-SHA256 pseudonymization and k-anonymity helpers (stdlib-only)."""
from __future__ import annotations
import hashlib, hmac
from collections import Counter
from typing import Any, Dict, List


def pseudonymize_identifier(raw_value: str, salt: str) -> str:
    if not isinstance(salt, str) or not salt:
        raise ValueError("salt must be non-empty string")
    return hmac.new(salt.encode("utf-8"), str(raw_value).strip().encode("utf-8"), hashlib.sha256).hexdigest()[:16]


def suppress_small_cohorts(rows: List[Dict[str, Any]], cohort_key: str, k_min: int = 5) -> Dict[str, Any]:
    if not isinstance(k_min, int) or isinstance(k_min, bool) or k_min < 2:
        raise ValueError("k_min must be int >= 2")
    rows = list(rows or [])
    counts = Counter(str(r.get(cohort_key)) for r in rows if isinstance(r, dict))
    kept = [r for r in rows if isinstance(r, dict) and counts.get(str(r.get(cohort_key)), 0) >= k_min]
    suppressed = len(rows) - len(kept)
    return {"ok": True, "k_min": k_min, "kept_count": len(kept), "suppressed_count": suppressed, "rows": kept}
