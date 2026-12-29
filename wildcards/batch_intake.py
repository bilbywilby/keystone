"""Batch claim intake normalizer (stdlib-only).

Accepts a single JSON object, a JSON array of objects, or NDJSON lines.
Returns per-record normalized items with deterministic offsets/indexes.
Fail-closed per record; never drops valid rows because another row is bad.
"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Tuple


def normalize_batch(raw_bytes: bytes) -> List[Dict[str, Any]]:
    """Return list of {"index": int, "offset": int|None, "ok": bool, "claim": obj|None, "error": str|None, "raw_sha256": str}."""
    import hashlib

    text = raw_bytes.decode("utf-8")
    stripped = text.strip()
    items: List[Dict[str, Any]] = []
    if not stripped:
        return [{"index": 0, "offset": 0, "ok": False, "claim": None, "error": "EMPTY_INPUT", "raw_sha256": hashlib.sha256(raw_bytes).hexdigest()}]

    # Try JSON first (object or array)
    try:
        obj = json.loads(stripped)
    except Exception:
        obj = None

    if isinstance(obj, dict):
        return [{"index": 0, "offset": 0, "ok": True, "claim": obj, "error": None, "raw_sha256": hashlib.sha256(raw_bytes).hexdigest()}]
    if isinstance(obj, list):
        for i, item in enumerate(obj):
            if isinstance(item, dict):
                raw = json.dumps(item, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
                items.append({"index": i, "offset": None, "ok": True, "claim": item, "error": None, "raw_sha256": hashlib.sha256(raw).hexdigest()})
            else:
                raw = json.dumps(item, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
                items.append({"index": i, "offset": None, "ok": False, "claim": None, "error": "ITEM_NOT_OBJECT", "raw_sha256": hashlib.sha256(raw).hexdigest()})
        return items

    # Fallback: NDJSON
    offset = 0
    for i, line in enumerate(text.splitlines()):
        line_raw = line.encode("utf-8")
        if not line.strip():
            offset += len(line_raw) + 1
            continue
        try:
            item = json.loads(line)
            if isinstance(item, dict):
                items.append({"index": i, "offset": offset, "ok": True, "claim": item, "error": None, "raw_sha256": hashlib.sha256(line_raw).hexdigest()})
            else:
                items.append({"index": i, "offset": offset, "ok": False, "claim": None, "error": "ITEM_NOT_OBJECT", "raw_sha256": hashlib.sha256(line_raw).hexdigest()})
        except Exception as exc:
            items.append({"index": i, "offset": offset, "ok": False, "claim": None, "error": f"JSON_ERROR:{type(exc).__name__}", "raw_sha256": hashlib.sha256(line_raw).hexdigest()})
        offset += len(line_raw) + 1
    if not items:
        items.append({"index": 0, "offset": 0, "ok": False, "claim": None, "error": "NO_RECORDS", "raw_sha256": hashlib.sha256(raw_bytes).hexdigest()})
    return items
