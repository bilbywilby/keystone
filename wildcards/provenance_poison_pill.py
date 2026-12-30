"""Deterministic provenance & poison-pill verifier for audit artifacts (stdlib only)."""

from __future__ import annotations

import hashlib
import hmac
import json
import re
from typing import Any

_POISON_PATTERNS = (
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"system\s+prompt\s*:", re.IGNORECASE),
    re.compile(r"<\s*script\b", re.IGNORECASE),
    re.compile(r"tool_call\s*:", re.IGNORECASE),
)

_REQUIRED_FIELDS = ("source_id", "retrieved_at", "sha256")


def canonical_sha256(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def verify_provenance_records(payload: dict[str, Any]) -> dict[str, Any]:
    """Check records for missing provenance, digest mismatches, and prompt/markup poison pills.

    Expected payload keys:
      - records: list of dicts with id, provenance (dict), content (str|dict), expected_chain_prev (optional)
    """
    records = list(payload.get("records") or [])
    quarantined: list[dict[str, Any]] = []
    verified_count = 0

    for idx, rec in enumerate(records):
        if not isinstance(rec, dict):
            quarantined.append({"index": idx, "id": f"rec_{idx}", "reasons": ["MALFORMED_RECORD_NOT_OBJECT"], "computed_sha256": ""})
            continue
        rec_id = str(rec.get("id") or f"rec_{idx}")
        prov = rec.get("provenance") if isinstance(rec.get("provenance"), dict) else {}
        content = rec.get("content", "")
        reasons: list[str] = []

        for field in _REQUIRED_FIELDS:
            if not str(prov.get(field) or "").strip():
                reasons.append(f"MISSING_{field.upper()}")

        declared_hash = str(prov.get("sha256") or "").strip().lower()
        computed_hash = canonical_sha256(content)
        if declared_hash and len(declared_hash) == 64:
            if not hmac.compare_digest(declared_hash, computed_hash):
                reasons.append("DIGEST_MISMATCH_POISON_PILL")
        elif "MISSING_SHA256" not in reasons:
            reasons.append("MALFORMED_SHA256")

        text_blob = content if isinstance(content, str) else json.dumps(content, sort_keys=True)
        for pat in _POISON_PATTERNS:
            if pat.search(text_blob):
                reasons.append("INJECTION_OR_MARKUP_POISON_PILL")
                break

        if reasons:
            quarantined.append(
                {
                    "index": idx,
                    "id": rec_id,
                    "reasons": sorted(set(reasons)),
                    "computed_sha256": computed_hash,
                }
            )
        else:
            verified_count += 1

    next_steps = []
    if quarantined:
        next_steps.append("Do not cite or export quarantined records; obtain verified source records with matching SHA-256 provenance before use.")
    else:
        next_steps.append("All records verified; keep provenance hashes with any exported dispute packet.")
    return {
        "engine": "provenance_poison_pill",
        "total_records": len(records),
        "verified_count": verified_count,
        "quarantined_count": len(quarantined),
        "poison_pill_detected": bool(quarantined),
        "quarantined": quarantined,
        "next_steps": next_steps,
    }
