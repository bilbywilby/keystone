"""Build a deterministic blocker-to-action queue from unknowns ledger (stdlib-only).

Purpose:
  Rank unresolved blockers so real users know what to do next.
  Fail-closed: invalid blocker records raise.

Ranking (deterministic):
  1) HARD_BLOCK before SOFT_BLOCK
  2) higher known min exposure first (unknown exposure sorts after known nonzero? no - keep explicit)
  3) missing prompt key last
  4) blocker_id tie-break
"""
from __future__ import annotations
from typing import Any

try:
    from unknowns_ledger import validate_blocker
except Exception:  # pragma: no cover
    from .unknowns_ledger import validate_blocker  # type: ignore

RESOLVED = {"VERIFIED_BY_VOB", "DOCUMENT_INGESTED", "WAIVED_WITH_NOTE"}


def build_action_queue(records: list[dict[str, Any]]) -> dict[str, Any]:
    items = []
    for rec in records:
        errs = validate_blocker(rec)
        if errs:
            raise ValueError("invalid blocker: " + ",".join(errs))
        if rec.get("resolution_status") in RESOLVED:
            continue
        sev = rec.get("blocking_severity")
        exp = rec.get("estimated_exposure_cents")
        items.append({
            "blocker_id": rec["blocker_id"],
            "claim_token": rec["claim_token"],
            "severity": sev,
            "artifact_type": rec["artifact_type"],
            "term_domain": rec["term_domain"],
            "vob_prompt_key": rec.get("vob_prompt_key"),
            "estimated_exposure_cents": exp,
            "exposure_known": exp is not None,
            "action": "Call/verify via VoB checklist and collect written evidence" if rec.get("vob_prompt_key") else "Identify governing document and verify missing term",
            "blocked_export": sev == "HARD_BLOCK",
        })
    def key(x):
        sev_rank = 0 if x["severity"] == "HARD_BLOCK" else 1
        # known exposure desc, unknown after known
        known = 0 if x["exposure_known"] else 1
        exp_rank = -(x["estimated_exposure_cents"] or 0)
        has_prompt = 0 if x["vob_prompt_key"] else 1
        return (sev_rank, known, exp_rank, has_prompt, x["blocker_id"])
    items.sort(key=key)
    for i, it in enumerate(items, start=1):
        it["priority"] = i
    return {
        "status": "BLOCKED" if any(i["blocked_export"] for i in items) else ("OK" if not items else "ACTION_NEEDED"),
        "unresolved_count": len(items),
        "hard_block_count": sum(1 for i in items if i["severity"] == "HARD_BLOCK"),
        "items": items,
    }
