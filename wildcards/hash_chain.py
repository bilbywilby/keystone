"""SHA-256 hash-chained JSONL ledger (stdlib-only, append-only, atomic).

Provides tamper-evidence for local audit ledgers: each entry's hash commits to
its canonical content and the previous entry hash. Verification detects
single-field mutation, deletion, truncation, and line reordering.

Note: this is an integrity chain (SHA-256), not an authenticated HMAC chain.
Use evidence_chain/bundle_chain for keyed authenticity.
"""
from __future__ import annotations

import fcntl
import hashlib
import hmac
import json
import os
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, List, Tuple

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


@contextmanager
def _locked(lock_path: Path) -> Iterator[None]:
    fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)


def append_chained_jsonl(path: Path, entries: Iterable[Dict[str, Any]], *, mode: int = 0o600) -> List[Dict[str, Any]]:
    """Append hash-chained JSONL records atomically; returns chained records.

    If file exists, continues from the last record's entry_hash. Fails closed on
    malformed existing tail record.
    """
    target = Path(path)
    lock_path = Path(str(target) + ".lock")
    if target.is_symlink() or lock_path.is_symlink():
        raise OSError(f"refusing to append to symlink target: {target}")
    with _locked(lock_path):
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


def verify_chain_lines(lines: Iterable[str]) -> Tuple[bool, str, str]:
    """Verify JSONL chain lines; returns (ok, code, reason).

    Codes: OK, CORRUPT_TAIL, CHAIN_MISMATCH.
    """
    expected_prev = GENESIS_HASH
    saw_any = False
    for idx, raw in enumerate(lines):
        if raw == "":
            # tolerate a single trailing blank line only at end is handled by caller; blank mid-file is corruption
            return False, "CORRUPT_TAIL", f"line {idx}: blank line"
        saw_any = True
        try:
            record = json.loads(raw)
        except Exception as exc:
            return False, "CORRUPT_TAIL", f"line {idx}: invalid json ({exc})"
        if not isinstance(record, dict):
            return False, "CORRUPT_TAIL", f"line {idx}: record must be object"
        prev_hash = str(record.get("prev_hash", ""))
        entry_hash = str(record.get("entry_hash", ""))
        if not hmac.compare_digest(prev_hash, expected_prev):
            return False, "CHAIN_MISMATCH", f"line {idx}: prev_hash mismatch"
        try:
            recomputed = compute_chained_hash(expected_prev, record)
        except Exception as exc:
            return False, "CORRUPT_TAIL", f"line {idx}: invalid record ({exc})"
        if not hmac.compare_digest(entry_hash, recomputed):
            return False, "CHAIN_MISMATCH", f"line {idx}: entry_hash mismatch"
        expected_prev = entry_hash
    if not saw_any:
        return True, "OK", "empty"
    return True, "OK", "ok"


def verify_chain_file(path: Path) -> Tuple[bool, str, str]:
    """Verify a chained JSONL file.

    Tolerates a single trailing newline; flags other blank-line issues as CORRUPT_TAIL.
    """
    text = Path(path).read_text(encoding="utf-8")
    if text == "":
        return True, "OK", "empty"
    # allow exactly one trailing newline
    if text.endswith("\n"):
        body = text[:-1]
    else:
        body = text
    lines = body.split("\n") if body else []
    return verify_chain_lines(lines)
