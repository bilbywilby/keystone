"""#M3-7: Aggregate pseudonymized entity patterns (no raw PII)."""
from __future__ import annotations

from typing import Any, Dict, Iterable, List


_ROLE_ALIASES = {
    "provider": "provider",
    "facility": "provider",
    "insurer": "insurer",
    "payer": "insurer",
    "collector": "collector",
    "agency": "collector",
}


def _norm_role(value: object) -> str:
    role = str(value or "unknown").strip().lower()
    return _ROLE_ALIASES.get(role, role or "unknown")


def aggregate_patterns(records: Iterable[Dict[str, Any]], min_claim_count: int = 1) -> Dict[str, Any]:
    """Aggregate claim/flag counts per pseudonymized entity.

    Each record: {entity_hash, role, claim_id_hash, statutes:[...], severity}
    entity_hash/claim_id_hash must already be pseudonymized.
    """
    if not isinstance(min_claim_count, int) or min_claim_count < 1:
        raise ValueError("min_claim_count must be >= 1")
    buckets: Dict[str, Dict[str, Any]] = {}
    invalid = 0
    for rec in records:
        if not isinstance(rec, dict):
            invalid += 1
            continue
        entity_hash = str(rec.get("entity_hash") or "").strip()
        role = _norm_role(rec.get("role"))
        if not entity_hash:
            invalid += 1
            continue
        key = f"{role}|{entity_hash}"
        bucket = buckets.setdefault(key, {
            "entity_hash": entity_hash,
            "role": role,
            "claim_hashes": set(),
            "flag_count": 0,
            "statutes": {},
            "high_severity": 0,
        })
        claim_hash = str(rec.get("claim_id_hash") or "").strip()
        if claim_hash:
            bucket["claim_hashes"].add(claim_hash)
        bucket["flag_count"] += 1
        if str(rec.get("severity") or "").lower() in ("high", "critical"):
            bucket["high_severity"] += 1
        statutes = rec.get("statutes")
        if isinstance(statutes, list):
            for s in statutes:
                name = str(s).strip()
                if name:
                    bucket["statutes"][name] = bucket["statutes"].get(name, 0) + 1

    rows: List[Dict[str, Any]] = []
    for bucket in buckets.values():
        claim_count = len(bucket["claim_hashes"])
        if claim_count < min_claim_count:
            continue
        rows.append({
            "entity_hash": bucket["entity_hash"],
            "role": bucket["role"],
            "claim_count": claim_count,
            "flag_count": bucket["flag_count"],
            "high_severity": bucket["high_severity"],
            "top_statutes": [{"statute": k, "count": v} for k, v in sorted(bucket["statutes"].items(), key=lambda kv: (-kv[1], kv[0]))[:5]],
        })
    rows.sort(key=lambda r: (-r["flag_count"], -r["high_severity"], r["role"], r["entity_hash"]))
    return {"schema_version": "1.1", "entities": rows, "entity_count": len(rows), "invalid_records": invalid}
