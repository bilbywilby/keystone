from __future__ import annotations

import hashlib
import json
from typing import Any


def _canonical_json(payload: Any) -> bytes:
    return (json.dumps(payload, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def reconcile_claim_eob(lines: list[dict[str, object]]) -> dict[str, object]:
    edges: list[dict[str, str]] = []
    conflicts: list[dict[str, object]] = []
    seen_cpt: dict[str, int] = {}

    for row in lines:
        cpt = str(row["cpt"])
        billed = int(row["billed_cents"])
        allowed = int(row["allowed_cents"])
        adj = str(row.get("adjustment_code", ""))
        vob_status = str(row.get("vob_status", "VERIFIED"))
        node_id = _sha256_bytes(_canonical_json(row))[:16]
        edges.append({"node": node_id, "cpt": cpt, "adj": adj, "vob": vob_status})

        if cpt in seen_cpt and seen_cpt[cpt] != billed:
            conflicts.append({"cpt": cpt, "reason": "duplicate_cpt_billed_mismatch"})
        seen_cpt[cpt] = billed

        if allowed > billed:
            conflicts.append({"cpt": cpt, "reason": "allowed_exceeds_billed"})
        if vob_status == "UNVERIFIED_CONTRACT_TERM":
            conflicts.append({"cpt": cpt, "reason": "unverified_vob_term"})

    return {"nodes": len(edges), "edges": edges, "conflicts": conflicts}
