"""Deterministic local MRF benchmark index with SHA-256 provenance (stdlib-only)."""
from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List

from .money import to_cents as _money_to_cents


def _to_cents_any(v: Any) -> int | None:
    if v is None or isinstance(v, bool) or isinstance(v, float):
        return None
    try:
        if isinstance(v, int):
            return v
        s = str(v).strip().replace("$", "").replace(",", "")
        if not s:
            return None
        if "." in s:
            from decimal import Decimal, ROUND_HALF_UP
            return int((Decimal(s) * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        return _money_to_cents(s, "amount")
    except Exception:
        return None


def build_mrf_index(rows: List[Dict[str, Any]], *, source_label: str = "mrf") -> Dict[str, Any]:
    canonical = json.dumps(rows, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    snapshot_sha256 = hashlib.sha256(canonical).hexdigest()
    index: Dict[str, List[int]] = {}
    kept = 0
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        code = str(row.get("code") or row.get("cpt") or row.get("hcpcs") or "").strip().upper()
        if not code:
            continue
        npi = str(row.get("npi") or row.get("billing_npi") or "").strip()
        dos = str(row.get("dos") or row.get("service_date") or row.get("date") or "").strip()[:7]
        cash = _to_cents_any(row.get("cash_cents", row.get("negotiated_rate", row.get("benchmark_cents"))))
        if cash is None:
            continue
        for key in (f"{code}|{npi}|{dos}", f"{code}|{npi}|", f"{code}||"):
            index.setdefault(key, []).append(cash)
        kept += 1
    # store medians for compactness
    compact = {k: sorted(v)[len(v)//2] for k, v in index.items()}
    return {"engine": "mrf_index_cache", "source": source_label, "snapshot_sha256": snapshot_sha256,
            "row_count": len(rows or []), "indexed_rows": kept, "key_count": len(compact), "index": compact,
            "summary": f"Indexed {kept} MRF row(s) into {len(compact)} key(s); snapshot {snapshot_sha256[:12]}…",
            "next_steps": ["Use lookup_benchmark/code index when running benchmark gate or autopilot."],
            "disclaimer": "Informational only. Verify MRF source/date/provenance before dispute use."}


def lookup_benchmark(index_doc: Dict[str, Any], *, code: str, npi: str = "", dos: str = "") -> Dict[str, Any]:
    idx = (index_doc or {}).get("index") or {}
    code = str(code or "").strip().upper()
    npi = str(npi or "").strip()
    dos = str(dos or "").strip()[:7]
    for key in (f"{code}|{npi}|{dos}", f"{code}|{npi}|", f"{code}||"):
        if key in idx:
            return {"found": True, "key": key, "benchmark_cents": int(idx[key])}
    return {"found": False, "key": None, "benchmark_cents": None}
