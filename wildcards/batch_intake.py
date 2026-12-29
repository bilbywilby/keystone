"""Batch claim intake normalizer (stdlib-only).

Accepts a single JSON object, a JSON array of objects, legacy wrapper dicts
({"claims":[...]} / {"records":[...]}), or NDJSON lines.
Returns per-record normalized items with deterministic offsets/indexes.
Fail-closed per record; never drops valid rows because another row is bad.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List, Optional


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def normalize_batch(raw_bytes: bytes, *, batch_format: str = "auto", max_records: int = 10000) -> Dict[str, Any]:
    """Return {"items":[...], "batch": bool, "error": str|None}.

    Each item: {"index","source_locator","offset","ok","claim","error","raw_sha256"}.
    """
    if batch_format not in ("auto", "json", "ndjson"):
        raise ValueError("batch_format must be auto|json|ndjson")
    if not isinstance(max_records, int) or isinstance(max_records, bool) or max_records < 1:
        raise ValueError("max_records must be positive int")

    text = raw_bytes.decode("utf-8")
    stripped = text.strip()
    if not stripped:
        return {"items": [{"index": 0, "source_locator": "file:0", "offset": 0, "ok": False, "claim": None, "error": "EMPTY_INPUT", "raw_sha256": _sha(raw_bytes)}], "batch": True, "error": "EMPTY_INPUT"}

    def parse_json():
        try:
            return json.loads(stripped), None
        except Exception as exc:
            return None, f"JSON_DECODE_ERROR:{type(exc).__name__}"

    def items_from_array(arr: List[Any], locator_prefix: str) -> List[Dict[str, Any]]:
        items: List[Dict[str, Any]] = []
        for i, item in enumerate(arr):
            if i >= max_records:
                items.append({"index": i, "source_locator": f"{locator_prefix}[{i}]", "offset": None, "ok": False, "claim": None, "error": "RECORD_LIMIT_EXCEEDED", "raw_sha256": _sha(raw_bytes)})
                return items
            raw = json.dumps(item, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
            if isinstance(item, dict):
                items.append({"index": i, "source_locator": f"{locator_prefix}[{i}]", "offset": None, "ok": True, "claim": item, "error": None, "raw_sha256": _sha(raw)})
            else:
                items.append({"index": i, "source_locator": f"{locator_prefix}[{i}]", "offset": None, "ok": False, "claim": None, "error": "ITEM_NOT_OBJECT", "raw_sha256": _sha(raw)})
        return items

    def parse_ndjson() -> List[Dict[str, Any]]:
        items: List[Dict[str, Any]] = []
        offset = 0
        idx = 0
        for line_no, line in enumerate(text.splitlines(), start=1):
            line_raw = line.encode("utf-8")
            if not line.strip():
                offset += len(line_raw) + 1
                continue
            if idx >= max_records:
                items.append({"index": idx, "source_locator": f"line:{line_no}", "offset": offset, "ok": False, "claim": None, "error": "RECORD_LIMIT_EXCEEDED", "raw_sha256": _sha(line_raw)})
                return items
            try:
                item = json.loads(line)
                if isinstance(item, dict):
                    items.append({"index": idx, "source_locator": f"line:{line_no}", "offset": offset, "ok": True, "claim": item, "error": None, "raw_sha256": _sha(line_raw)})
                else:
                    items.append({"index": idx, "source_locator": f"line:{line_no}", "offset": offset, "ok": False, "claim": None, "error": "ITEM_NOT_OBJECT", "raw_sha256": _sha(line_raw)})
            except Exception as exc:
                items.append({"index": idx, "source_locator": f"line:{line_no}", "offset": offset, "ok": False, "claim": None, "error": f"JSON_ERROR:{type(exc).__name__}", "raw_sha256": _sha(line_raw)})
            idx += 1
            offset += len(line_raw) + 1
        if not items:
            items.append({"index": 0, "source_locator": "file:0", "offset": 0, "ok": False, "claim": None, "error": "NO_RECORDS", "raw_sha256": _sha(raw_bytes)})
        return items

    obj, err = (None, None)
    if batch_format in ("auto", "json"):
        obj, err = parse_json()

    if obj is None:
        if batch_format == "json":
            return {"items": [{"index": 0, "source_locator": "file:0", "offset": 0, "ok": False, "claim": None, "error": err or "JSON_DECODE_ERROR", "raw_sha256": _sha(raw_bytes)}], "batch": True, "error": err or "JSON_DECODE_ERROR"}
        # auto/ndjson fallback
        items = parse_ndjson()
        batch = len(items) > 1 or batch_format == "ndjson" or any(i.get("error") for i in items)
        return {"items": items, "batch": batch, "error": None}

    if isinstance(obj, dict):
        # legacy wrapper
        for key in ("claims", "records"):
            if key in obj:
                if not isinstance(obj[key], list):
                    return {"items": [{"index": 0, "source_locator": f"{key}", "offset": 0, "ok": False, "claim": None, "error": "INVALID_CONTAINER_SHAPE", "raw_sha256": _sha(raw_bytes)}], "batch": True, "error": "INVALID_CONTAINER_SHAPE"}
                return {"items": items_from_array(obj[key], key), "batch": True, "error": None}
        # single claim object
        return {"items": [{"index": 0, "source_locator": "json:0", "offset": 0, "ok": True, "claim": obj, "error": None, "raw_sha256": _sha(raw_bytes)}], "batch": False, "error": None}
    if isinstance(obj, list):
        return {"items": items_from_array(obj, "json"), "batch": True, "error": None}

    return {"items": [{"index": 0, "source_locator": "file:0", "offset": 0, "ok": False, "claim": None, "error": "UNSUPPORTED_TOP_LEVEL_TYPE", "raw_sha256": _sha(raw_bytes)}], "batch": True, "error": "UNSUPPORTED_TOP_LEVEL_TYPE"}

