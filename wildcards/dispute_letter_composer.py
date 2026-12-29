"""Fail-closed JSONL dispute letter composer gated on vob_term_partition (stdlib-only)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

from .common import atomic_write_bytes
from .vob_term_partition import partition_vob_terms


def _format_usd(cents: int) -> str:
    if isinstance(cents, bool) or not isinstance(cents, int):
        raise TypeError("cents must be int")
    sign = "-" if cents < 0 else ""
    mag = abs(cents)
    return f"{sign}${mag // 100}.{mag % 100:02d}"


def load_vob_jsonl(lines: Iterable[str]) -> List[Dict[str, Any]]:
    terms: List[Dict[str, Any]] = []
    for line_no, raw in enumerate(lines, start=1):
        text = raw.strip()
        if not text:
            continue
        obj = json.loads(text)
        if not isinstance(obj, dict):
            raise ValueError(f"Line {line_no} must be a JSON object")
        amt = obj.get("amount_cents")
        if isinstance(amt, bool) or not isinstance(amt, int):
            raise TypeError(f"line_{line_no}.amount_cents must be int cents")
        terms.append({
            "term_id": str(obj.get("term_id", "")),
            "claim_id": str(obj.get("claim_id", "")),
            "status": str(obj.get("status", "")),
            "amount_cents": amt,
            "citation": str(obj.get("citation", "")),
            "description": str(obj.get("description", "")),
        })
    return terms


def compose_dispute_letter(claim_id: str, lines: Iterable[str], *, billed_cents: int = 0, strict_raise: bool = False) -> Dict[str, Any]:
    if isinstance(billed_cents, bool) or not isinstance(billed_cents, int):
        raise TypeError("billed_cents must be int")
    terms = load_vob_jsonl(lines)
    part = partition_vob_terms(terms)
    issues = list(part.get("issues") or [])
    verified = list(part.get("verified") or [])
    unverified = list(part.get("unverified") or [])
    verified_total_cents = sum(int(t.get("amount_cents", 0)) for t in verified)
    unverified_total_cents = sum(int(t.get("amount_cents", 0)) for t in unverified)
    unverified_ids = [str(t.get("term_id")) for t in unverified]
    blocked = bool(unverified) or bool(issues)

    if strict_raise and blocked:
        raise ValueError(f"Blocked final demand: unverified={unverified_ids} issues={issues}")

    if blocked:
        hold_lines = [
            f"CLAIM {claim_id} — DEMAND TOTAL WITHHELD (FAIL-CLOSED GATE)",
            f"Verified floor subtotal (non-final): {_format_usd(verified_total_cents)}",
            f"Unverified hold: {_format_usd(unverified_total_cents)} across {len(unverified)} item(s)",
            "Blocking terms requiring primary contract/EOB citations:",
        ]
        for t in unverified:
            hold_lines.append(f"- {t.get('term_id','')} ({_format_usd(int(t.get('amount_cents',0)))}): UNVERIFIED_CONTRACT_TERM")
        for issue in issues:
            hold_lines.append(f"- ISSUE {issue.get('code')}: {issue}")
        letter = "\n".join(hold_lines) + "\n"
    else:
        final_demand = billed_cents - verified_total_cents
        letter = (
            f"CLAIM {claim_id} — FINAL DEMAND\n"
            f"Billed Baseline: {_format_usd(billed_cents)}\n"
            f"Verified Credits / Statutory Floors: {_format_usd(verified_total_cents)}\n"
            f"Final Demand Total: {_format_usd(final_demand)}\n"
            f"Verified items: {len(verified)}\n"
        )

    return {
        "claim_id": claim_id,
        "status": "BLOCKED_UNVERIFIED_TERMS" if blocked else "READY_FOR_DISPUTE",
        "blocked": blocked,
        "verified_total_cents": verified_total_cents,
        "unverified_total_cents": unverified_total_cents,
        "final_demand_cents": None if blocked else (billed_cents - verified_total_cents),
        "unverified_term_ids": unverified_ids,
        "issues": issues,
        "letter_text": letter,
    }


def compose_from_jsonl(ledger_path: Path, output_letter_path: Path, *, claim_id: str, billed_cents: int = 0, strict_raise: bool = False) -> Dict[str, Any]:
    with Path(ledger_path).open("r", encoding="utf-8") as fh:
        result = compose_dispute_letter(claim_id, fh, billed_cents=billed_cents, strict_raise=strict_raise)
    atomic_write_bytes(Path(output_letter_path), result["letter_text"].encode("utf-8"), mode=0o600)
    return result
