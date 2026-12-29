"""#M3-5: Deterministic dispute packet build request/result contract."""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Dict, List


_PII_HINT = re.compile(r"\b(\d{3}-\d{2}-\d{4}|[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")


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
        "schema_version": "1.1",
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
    if len(req["notes"]) > 2000:
        raise ValueError("notes too long (max 2000 chars)")
    req["notes_safe"] = not bool(_PII_HINT.search(req["notes"]))
    req["warnings"] = [] if req["notes_safe"] else ["notes_may_contain_pii"]
    return req


def packet_result(request: Dict[str, Any], rendered_body: str) -> Dict[str, Any]:
    """Return deterministic packet metadata for a rendered body (no timestamps)."""
    if not isinstance(request, dict):
        raise ValueError("request must be a dict")
    body = rendered_body if isinstance(rendered_body, str) else ""
    payload = json.dumps(request, sort_keys=True, separators=(",", ":")).encode("utf-8")
    request_hash = hashlib.sha256(payload).hexdigest()
    body_bytes = body.encode("utf-8")
    return {
        "schema_version": "1.1",
        "request_hash": request_hash,
        "template_id": request.get("template_id"),
        "claim_id_hash": request.get("claim_id_hash"),
        "body_sha256": hashlib.sha256(body_bytes).hexdigest(),
        "bytes": len(body_bytes),
        "status": "rendered",
    }


def render_markdown_packet(request: Dict[str, Any], citations: List[Dict[str, Any]] | None = None) -> str:
    """Render a deterministic markdown dispute packet (no PII, no timestamps)."""
    if not isinstance(request, dict):
        raise ValueError("request must be a dict")
    lines = [
        f"# Dispute Packet ({request.get('template_id', 'UNKNOWN')})",
        "",
        f"- Claim ID (hash): `{request.get('claim_id_hash', '')}`",
        f"- Request hash: `{hashlib.sha256(json.dumps(request, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()}`",
        f"- Findings: {', '.join(request.get('finding_ids') or []) or 'none'}",
        f"- Evidence: {', '.join(request.get('evidence_ids') or []) or 'none'}",
        "",
        "## Notes (user-provided, review for PII before sharing)",
        (request.get("notes") or "(none)"),
        "",
        "## Citations / Flags",
    ]
    for cit in (citations or []):
        if not isinstance(cit, dict):
            continue
        lines.append(f"- **{cit.get('rule_id','UNKNOWN')}** ({cit.get('statute','UNKNOWN')}): {cit.get('plain_summary','')}")
        if cit.get('source_ref'):
            lines.append(f"  - Source: {cit['source_ref']}")
    if not citations:
        lines.append("- (none)")
    lines += ["", "## Disclaimer", "Public information and audit workflow output only. Not legal or medical advice."]
    return "\n".join(lines) + "\n"
