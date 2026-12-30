"""Index local MRF snapshot rows for direct-pay variance lookups (stdlib-only)."""
from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List

from .mrf_provenance_guard import evaluate_mrf_rows


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def index_mrf_snapshot(
    *,
    rows: List[Dict[str, Any]],
    as_of: str | None = None,
    max_age_days: int = 365,
    source_name: str = "local_mrf_snapshot",
) -> Dict[str, Any]:
    rows = list(rows or [])
    guard = evaluate_mrf_rows(rows=rows, as_of=as_of, max_age_days=max_age_days)
    accepted_indexes = {int(r["index"]) for r in guard.get("accepted", [])}
    index: Dict[str, Dict[str, Any]] = {}
    accepted_rows: List[Dict[str, Any]] = []
    for i, row in enumerate(rows):
        if i not in accepted_indexes or not isinstance(row, dict):
            continue
        npi = str(row.get("npi") or row.get("type2_npi") or "").strip()
        code = str(row.get("code") or row.get("cpt") or row.get("hcpcs") or "").strip().upper()
        setting = str(row.get("setting") or row.get("place_of_service") or "any").strip().lower()
        key = f"{npi}|{code}|{setting}"
        rec = {
            "key": key,
            "npi": npi,
            "code": code,
            "setting": setting,
            "cash_cents": row.get("cash_cents"),
            "gross_cents": row.get("gross_cents"),
            "negotiated_cents": row.get("negotiated_cents"),
            "median_cents": row.get("median_cents"),
            "min_cents": row.get("min_cents"),
            "max_cents": row.get("max_cents"),
            "snapshot_sha256": row.get("snapshot_sha256") or row.get("source_hash"),
            "published_at": row.get("published_at") or row.get("effective_date") or row.get("snapshot_date"),
        }
        index[key] = rec
        accepted_rows.append(rec)
    snapshot_sha256 = _sha256_text(json.dumps(rows, sort_keys=True, separators=(",", ":"), ensure_ascii=False))
    return {
        "engine": "mrf_snapshot_indexer",
        "source_name": source_name,
        "snapshot_sha256": snapshot_sha256,
        "total_rows": len(rows),
        "accepted_count": len(accepted_rows),
        "quarantined_count": guard.get("quarantined_count", 0),
        "quarantined": guard.get("quarantined", []),
        "index": index,
        "accepted_rows": accepted_rows,
        "next_steps": [
            "Use accepted_rows as reference_rows for mrf_variance_engine/self_pay_dispute_engine; keep snapshot_sha256 with exhibits."
        ] if accepted_rows else ["No accepted MRF rows; refresh snapshot or fix quarantined fields (hash/date/code/NPI/amount)."],
        "disclaimer": "Informational only. Verify MRF source, NPI/setting, and snapshot date before disputing a bill.",
    }
