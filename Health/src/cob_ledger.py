"""JSONL + SHA-256 hash-chain helpers for COB reconciliation violations (stdlib-only)."""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from typing import Iterable

from src.cob_reconcile import InvariantViolation


def _sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def violation_record(violation: InvariantViolation, *, prev_hash: str = "0" * 64) -> dict:
    payload = asdict(violation)
    payload["prev_hash"] = prev_hash
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    payload["record_hash"] = _sha256_hex(canonical)
    return payload


def write_violations_jsonl(violations: Iterable[InvariantViolation], path: str, *, prev_hash: str = "0" * 64) -> str:
    """Append-free write (caller controls file). Returns final hash."""
    chain = prev_hash
    lines = []
    for v in violations:
        rec = violation_record(v, prev_hash=chain)
        chain = rec["record_hash"]
        lines.append(json.dumps(rec, sort_keys=True, ensure_ascii=False))
    with open(path, "w", encoding="utf-8") as f:
        for line in lines:
            f.write(line + "\n")
    return chain
