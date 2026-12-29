"""#11: Claim record indexing with duplicate/conflict detection (stdlib-only)."""
import hashlib
import json
from typing import Dict, List


def canonical_payload(record: dict) -> str:
    """Canonical JSON for a record (sorted keys, no whitespace)."""
    return json.dumps(record, sort_keys=True, separators=(",", ":"))


def payload_digest(record: dict) -> str:
    """SHA-256 of the canonical payload."""
    return hashlib.sha256(canonical_payload(record).encode("utf-8")).hexdigest()


def index_claims(records: List[dict]) -> Dict[str, object]:
    """Index claim records by claim_id.

    Records without a claim_id (or non-dict records) raise ValueError
    (fail-closed). Replayed records (same claim_id and same payload) are
    reported as DUPLICATE; conflicting payloads for the same claim_id are
    reported as CONFLICT.

    Returns {"ok": bool, "by_id": {claim_id: record}, "duplicates": [...]}.
    """
    by_id: Dict[str, dict] = {}
    digests: Dict[str, str] = {}
    duplicates: List[Dict[str, object]] = []
    for record in records:
        if not isinstance(record, dict):
            raise ValueError(f"claim record must be a dict, got {type(record)!r}")
        claim_id = record.get("claim_id")
        if not isinstance(claim_id, str) or not claim_id:
            raise ValueError(f"claim record missing claim_id: {record!r}")
        digest = payload_digest(record)
        if claim_id in by_id:
            if digests[claim_id] != digest:
                duplicates.append({
                    "claim_id": claim_id,
                    "reason": "CONFLICT",
                    "existing_sha256": digests[claim_id],
                    "incoming_sha256": digest,
                })
            else:
                duplicates.append({
                    "claim_id": claim_id,
                    "reason": "DUPLICATE",
                    "existing_sha256": digest,
                    "incoming_sha256": digest,
                })
            continue
        by_id[claim_id] = record
        digests[claim_id] = digest
    ok = all(d["reason"] == "DUPLICATE" for d in duplicates) if duplicates else True
    return {"ok": ok, "by_id": by_id, "duplicates": duplicates}
