"""MRF provenance / poison-pill guard for price rows (stdlib-only).

Quarantines stale, zeroed, unit-mismatched, or missing-provenance MRF rows
before they are cited in disputes. Deterministic.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Dict, List


def _d(v: Any) -> date | None:
    if not v:
        return None
    if isinstance(v, date):
        return v
    if isinstance(v, str) and v.strip():
        return date.fromisoformat(v.strip()[:10])
    return None


def evaluate_mrf_rows(
    *,
    rows: List[Dict[str, Any]],
    as_of: str | None = None,
    max_age_days: int = 365,
) -> Dict[str, Any]:
    as_of_d = _d(as_of) or date.today()
    if max_age_days < 0:
        raise ValueError("max_age_days must be non-negative")
    accepted: List[Dict[str, Any]] = []
    quarantined: List[Dict[str, Any]] = []
    for i, row in enumerate(rows):
        reasons: List[str] = []
        if not isinstance(row, dict):
            quarantined.append({"index": i, "npi": "", "code": "", "reasons": ["MALFORMED_ROW_NOT_OBJECT"]})
            continue
        code = str(row.get("code") or row.get("cpt") or row.get("hcpcs") or "").strip().upper()
        npi = str(row.get("npi") or row.get("type2_npi") or "").strip()
        if not code:
            reasons.append("MISSING_CODE")
        if not npi:
            reasons.append("MISSING_NPI")
        # amount checks
        amount_keys = [k for k in ("cash_cents", "gross_cents", "negotiated_cents", "median_cents", "min_cents", "max_cents") if k in row]
        if amount_keys:
            for k in amount_keys:
                v = row.get(k)
                try:
                    iv = int(v)
                except Exception:
                    reasons.append(f"INVALID_AMOUNT:{k}")
                    continue
                if iv == 0:
                    reasons.append(f"ZERO_AMOUNT:{k}")
                if iv < 0:
                    reasons.append(f"NEGATIVE_AMOUNT:{k}")
        else:
            reasons.append("MISSING_AMOUNT_FIELDS")

        # unit mismatch heuristic
        unit = str(row.get("unit") or row.get("billing_unit") or "").strip().lower()
        code_unit = str(row.get("code_unit") or "").strip().lower()
        if unit and code_unit and unit != code_unit:
            reasons.append("UNIT_MISMATCH")

        # staleness / attestation
        published = _d(row.get("published_at") or row.get("effective_date") or row.get("snapshot_date"))
        if published is None:
            reasons.append("MISSING_PUBLISHED_DATE")
        else:
            age = (as_of_d - published).days
            if age > max_age_days:
                reasons.append("STALE_SNAPSHOT")
            if age < 0:
                reasons.append("FUTURE_DATED")

        if not str(row.get("snapshot_sha256") or row.get("source_hash") or "").strip():
            reasons.append("MISSING_SNAPSHOT_HASH")

        rec = {"index": i, "npi": npi, "code": code, "reasons": sorted(set(reasons))}
        if reasons:
            quarantined.append(rec)
        else:
            accepted.append(rec)

    next_steps = []
    if quarantined:
        next_steps.append("Quarantine flagged MRF rows; refresh stale/missing-hash snapshots and confirm code/unit/amount fields before citing rates.")
    else:
        next_steps.append("MRF rows passed provenance checks; retain snapshot hash/date with any cited rate.")
    return {
        "engine": "mrf_provenance_guard",
        "as_of": as_of_d.isoformat(),
        "max_age_days": max_age_days,
        "total_rows": len(rows),
        "accepted_count": len(accepted),
        "quarantined_count": len(quarantined),
        "accepted": accepted,
        "quarantined": quarantined,
        "next_steps": next_steps,
    }
