"""Synthesize VoB call prompts from UNVERIFIED_CONTRACT_TERM blockers (stdlib-only, no PHI).

Purpose:
  Group open blockers into deterministic call-sheet items keyed by vob_prompt_key.
  Uses only scrubbed tokens/IDs from ledger records.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

try:
    from unknowns_ledger import validate_blocker
except Exception:  # pragma: no cover
    from .unknowns_ledger import validate_blocker  # type: ignore

RESOLVED = {"VERIFIED_BY_VOB", "DOCUMENT_INGESTED", "WAIVED_WITH_NOTE"}


def load_vob_checklist(path: Path) -> dict[str, dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    items = data.get("items")
    if not isinstance(items, list):
        raise ValueError("invalid vob checklist: items must be list")
    out: dict[str, dict[str, Any]] = {}
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("vob_prompt_key"), str):
            raise ValueError("invalid vob checklist item")
        out[item["vob_prompt_key"]] = item
    return out


def synthesize_vob_prompts(blockers: list[dict[str, Any]], checklist: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    """Return deterministic grouped prompt plan for unresolved blockers."""
    checklist = checklist or {}
    groups: dict[str, dict[str, Any]] = {}
    unresolved = []
    for rec in blockers:
        errs = validate_blocker(rec)
        if errs:
            raise ValueError("invalid blocker: " + ",".join(errs))
        if rec.get("resolution_status") in RESOLVED:
            continue
        unresolved.append(rec)
        key = rec.get("vob_prompt_key") or f"UNMAPPED::{rec.get('artifact_type')}::{rec.get('term_domain')}"
        g = groups.setdefault(key, {
            "vob_prompt_key": rec.get("vob_prompt_key"),
            "artifact_type": rec["artifact_type"],
            "term_domain": rec["term_domain"],
            "rating_area": rec["rating_area"],
            "blocker_ids": [],
            "claim_tokens": [],
            "severity_max": "SOFT_BLOCK",
            "prompt_en": checklist.get(key, {}).get("en"),
            "prompt_es": checklist.get(key, {}).get("es"),
            "evidence": checklist.get(key, {}).get("evidence", []),
        })
        g["blocker_ids"].append(rec["blocker_id"])
        if rec["claim_token"] not in g["claim_tokens"]:
            g["claim_tokens"].append(rec["claim_token"])
        if rec["blocking_severity"] == "HARD_BLOCK":
            g["severity_max"] = "HARD_BLOCK"
    # deterministic ordering
    items = []
    for k in sorted(groups.keys()):
        g = groups[k]
        g["blocker_ids"] = sorted(set(g["blocker_ids"]))
        g["claim_tokens"] = sorted(set(g["claim_tokens"]))
        items.append(g)
    hard = sum(1 for r in unresolved if r.get("blocking_severity") == "HARD_BLOCK")
    return {
        "status": "BLOCKED" if unresolved else "OK",
        "unresolved_count": len(unresolved),
        "unresolved_hard_block_count": hard,
        "items": items,
    }
