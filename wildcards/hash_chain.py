"""SHA-256 hash-chained JSONL ledger (stdlib-only, append-only, atomic).

Provides tamper-evidence for local audit ledgers: each entry's hash commits to
its canonical content and the previous entry hash. Verification detects
single-field mutation, deletion, truncation, and line reordering.

Note: this is an integrity chain (SHA-256), not an authenticated HMAC chain.
Use evidence_chain/bundle_chain for keyed authenticity.
"""
from __future__ import annotations

import hashlib
import hmac
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

from .atomic_io import atomic_write_text

__all__ = [
    "GENESIS_HASH",
    "canonical_entry_digest",
    "compute_chained_hash",
    "append_chained_jsonl",
    "verify_chain_lines",
    "verify_chain_file",
]

GENESIS_HASH = "0" * 64


def _canonical_payload(entry: Dict[str, Any]) -> str:
    payload = {k: v for k, v in entry.items() if k not in {"prev_hash", "entry_hash"}}
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def canonical_entry_digest(entry: Dict[str, Any]) -> str:
    """SHA-256 hex digest of entry content (excluding chain fields)."""
    if not isinstance(entry, dict):
        raise ValueError(f"entry must be a dict, got {type(entry)!r}")
    return hashlib.sha256(_canonical_payload(entry).encode("utf-8")).hexdigest()


def compute_chained_hash(prev_hash: str, entry: Dict[str, Any]) -> str:
    """Chain hash = SHA-256("{prev_hash}:{body_hash}")."""
    if not isinstance(prev_hash, str) or len(prev_hash) != 64:
        raise ValueError("prev_hash must be a 64-char hex string")
    body_hash = canonical_entry_digest(entry)
    return hashlib.sha256(f"{prev_hash}:{body_hash}".encode("utf-8")).hexdigest()


def append_chained_jsonl(path: Path, entries: Iterable[Dict[str, Any]], *, mode: int = 0o600) -> List[Dict[str, Any]]:
    """Append hash-chained JSONL records atomically; returns chained records.

    If file exists, continues from the last record's entry_hash. Fails closed on
    malformed existing tail record.
    """
    target = Path(path)
    prev_hash = GENESIS_HASH
    existing = ""
    if target.exists():
        existing = target.read_text(encoding="utf-8")
        lines = existing.splitlines()
        if lines:
            last = json.loads(lines[-1])
            if not isinstance(last, dict) or "entry_hash" not in last:
                raise ValueError("existing ledger tail is missing entry_hash")
            prev_hash = str(last["entry_hash"])

    chained: List[Dict[str, Any]] = []
    new_lines: List[str] = []
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError(f"entry must be a dict, got {type(entry)!r}")
        record = dict(entry)
        record["prev_hash"] = prev_hash
        record["entry_hash"] = compute_chained_hash(prev_hash, record)
        chained.append(record)
        new_lines.append(json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False))
        prev_hash = record["entry_hash"]

    combined = existing + "".join(line + "\n" for line in new_lines)
    atomic_write_text(target, combined, mode=mode)
    return chained


def verify_chain_lines(lines: Iterable[str]) -> Tuple[bool, str]:
    """Verify JSONL chain lines; returns (ok, reason)."""
    expected_prev = GENESIS_HASH
    for idx, raw in enumerate(lines):
        try:
            record = json.loads(raw)
        except Exception as exc:
            return False, f"line {idx}: invalid json ({exc})"
        if not isinstance(record, dict):
            return False, f"line {idx}: record must be object"
        prev_hash = str(record.get("prev_hash", ""))
        entry_hash = str(record.get("entry_hash", ""))
        if not hmac.compare_digest(prev_hash, expected_prev):
            return False, f"line {idx}: prev_hash mismatch"
        try:
            recomputed = compute_chained_hash(expected_prev, record)
        except Exception as exc:
            return False, f"line {idx}: invalid record ({exc})"
        if not hmac.compare_digest(entry_hash, recomputed):
            return False, f"line {idx}: entry_hash mismatch"
        expected_prev = entry_hash
    return True, "ok"


def verify_chain_file(path: Path) -> Tuple[bool, str]:
    """Verify a chained JSONL file."""
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return verify_chain_lines(lines)
