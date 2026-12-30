"""Hash-chained local dispute timeline ledger (stdlib-only)."""
from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List


def _sha(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()


def build_dispute_timeline_ledger(*, case_id: str, events: List[Dict[str, Any]], prev_hash: str = "0" * 64) -> Dict[str, Any]:
    chain = []
    prev = str(prev_hash)
    for i, ev in enumerate(events or []):
        if not isinstance(ev, dict):
            raise ValueError(f"events[{i}] must be an object")
        item = {
            "index": i,
            "case_id": str(case_id),
            "ts": str(ev.get("ts") or ev.get("date") or ""),
            "event": str(ev.get("event") or ev.get("type") or ""),
            "note": str(ev.get("note") or ""),
            "amount_cents": ev.get("amount_cents"),
            "prev_hash": prev,
        }
        item["entry_hash"] = _sha(item)
        chain.append(item)
        prev = item["entry_hash"]
    return {
        "engine": "dispute_timeline_ledger",
        "case_id": str(case_id),
        "entry_count": len(chain),
        "head_hash": prev,
        "entries": chain,
        "next_steps": ["Keep this ledger with receipts, letters, and packet manifests; append responses/adjustments as they arrive."],
        "disclaimer": "Informational record only. Verify dates and amounts against source documents.",
    }
