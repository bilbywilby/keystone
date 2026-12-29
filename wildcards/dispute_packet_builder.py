"""#M3-5: Deterministic dispute packet build request/result contract."""
from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List


def _norm_str_list(values: object) -> List[str]:
    if not isinstance(values, list):
        return []
    out = []
    for v in values:
        if isinstance(v, str) and v.strip():
            out.append(v.strip())
    return sorted(set(out))


def build_packet_request(claim_id_hash: str, template_id: str, finding_ids: object, evidence_ids: object, notes: str = "") -> Dict[str, Any]:
    """Create a normalized packet request. notes must be non-PII user text."""
    req = {
        "schema_version": "1.0",
        "claim_id_hash": str(claim_id_hash or "").strip(),
        "template_id": str(template_id or "").strip(),
        "finding_ids": _norm_str_list(finding_ids),
        "evidence_ids": _norm_str_list(evidence_ids),
        "notes": str(notes or "").strip(),
    }
    if not req["claim_id_hash"]:
        raise ValueError("claim_id_hash is required")
    if not req["template_id"]:
        raise ValueError("template_id is required")
    return req


def packet_result(request: Dict[str, Any], rendered_body: str) -> Dict[str, Any]:
    """Return deterministic packet metadata for a rendered body (no timestamps)."""
    body = rendered_body if isinstance(rendered_body, str) else ""
    payload = json.dumps(request, sort_keys=True, separators=(",", ":")).encode("utf-8")
    request_hash = hashlib.sha256(payload).hexdigest()
    body_bytes = body.encode("utf-8")
    return {
        "schema_version": "1.0",
        "request_hash": request_hash,
        "template_id": request.get("template_id"),
        "claim_id_hash": request.get("claim_id_hash"),
        "body_sha256": hashlib.sha256(body_bytes).hexdigest(),
        "bytes": len(body_bytes),
        "status": "rendered",
    }
