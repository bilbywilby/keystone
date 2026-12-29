"""Selective-disclosure evidence vault (stdlib-only).

Builds content-addressed, redacted export bundles. Raw identifiers are
HMAC-redacted; hashes are retained for verification.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List, Optional

from .pii_guard import redact_record_nested

__all__ = ["build_disclosure_bundle"]


def _canon(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _sha256(obj: Any) -> str:
    return hashlib.sha256(_canon(obj).encode("utf-8")).hexdigest()


def build_disclosure_bundle(
    records: List[Dict[str, Any]],
    *,
    salt: bytes,
    recipient: str,
    include_raw: bool = False,
) -> Dict[str, Any]:
    """Create a selective-disclosure bundle.

    include_raw must be False for external exports. When False, PII is redacted.
    """
    if not isinstance(records, list):
        raise ValueError("records must be a list")
    items = []
    for rec in records:
        if not isinstance(rec, dict):
            raise ValueError("record must be dict")
        source_sha = _sha256(rec)
        if include_raw:
            exported = rec
            redacted = False
        else:
            exported, redacted = redact_record_nested(rec, salt)
        items.append({
            "source_sha256": source_sha,
            "exported_sha256": _sha256(exported),
            "redacted": redacted,
            "record": exported,
        })
    return {
        "schema_version": "1.0",
        "recipient": recipient,
        "include_raw": include_raw,
        "count": len(items),
        "items": items,
        "bundle_sha256": _sha256(items),
    }
