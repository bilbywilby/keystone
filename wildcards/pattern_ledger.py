"""#M3-7: Aggregate pseudonymized entity patterns (no raw PII)."""
from __future__ import annotations

from typing import Any, Dict, Iterable, List


def aggregate_patterns(records: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    """Aggregate claim/flag counts per pseudonymized entity.

    Each record: {entity_hash, role, claim_id_hash, statutes:[...], severity}
    entity_hash/claim_id_hash must already be pseudonymized.
    """
    buckets: Dict[str, Dict[str, Any]] = {}
    for rec in records:
        if not isinstance(rec, dict):
            continue
        entity_hash = str(rec.get("entity_hash") or "").strip()
        role = str(rec.get("role") or "unknown").strip().lower()
        if not entity_hash:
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
        if str(rec.get("severity") or "").lower() == "high":
            bucket["high_severity"] += 1
        statutes = rec.get("statutes")
        if isinstance(statutes, list):
            for s in statutes:
                name = str(s).strip()
                if name:
                    bucket["statutes"][name] = bucket["statutes"].get(name, 0) + 1

    rows: List[Dict[str, Any]] = []
    for bucket in buckets.values():
        rows.append({
            "entity_hash": bucket["entity_hash"],
            "role": bucket["role"],
            "claim_count": len(bucket["claim_hashes"]),
            "flag_count": bucket["flag_count"],
            "high_severity": bucket["high_severity"],
            "top_statutes": [{"statute": k, "count": v} for k, v in sorted(bucket["statutes"].items(), key=lambda kv: (-kv[1], kv[0]))[:5]],
        })
    rows.sort(key=lambda r: (-r["flag_count"], -r["high_severity"], r["role"], r["entity_hash"]))
    return {"schema_version": "1.0", "entities": rows, "entity_count": len(rows)}
