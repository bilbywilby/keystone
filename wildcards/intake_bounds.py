"""Bounded intake, schema checks, and quarantine for claim payloads (stdlib-only).

Fail-closed. No partial records. Quarantine is append-only JSONL.
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, Tuple

from .atomic_io import atomic_write_text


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

__all__ = [
    "MAX_PAYLOAD_BYTES",
    "MAX_NESTING_DEPTH",
    "MAX_ARRAY_LENGTH",
    "read_bounded",
    "validate_claim_schema",
    "sanitize_payload",
    "quarantine_record",
]

MAX_PAYLOAD_BYTES = 256 * 1024
MAX_NESTING_DEPTH = 20
MAX_ARRAY_LENGTH = 500

_CENTS_FIELDS = {
    "allowed_cents", "billed_cents", "paid_cents", "deductible_cents",
    "coinsurance_cents", "copay_cents", "patient_balance_billing_cents",
    "qualifying_payment_amount_cents", "qpa_cents", "reported_coinsurance_cents",
    "deductible_applied_cents", "max_allowed_coinsurance_cents", "overcharge_cents",
}
_DOLLAR_FIELDS = {"allowed_amount", "paid_amount", "billed_amount", "balance", "allowed", "paid"}


def read_bounded(path: Path, *, max_bytes: int = MAX_PAYLOAD_BYTES) -> bytes:
    """Read file bytes with a hard size bound (fail-closed)."""
    p = Path(path)
    data = p.read_bytes()
    if len(data) > max_bytes:
        raise ValueError(f"payload too large: {len(data)} bytes > {max_bytes}")
    return data


def _depth(value: Any, current: int = 0) -> int:
    if current > MAX_NESTING_DEPTH:
        return current
    if isinstance(value, dict):
        return max([current] + [_depth(v, current + 1) for v in value.values()]) if value else current
    if isinstance(value, list):
        if len(value) > MAX_ARRAY_LENGTH:
            raise ValueError(f"array length {len(value)} exceeds max {MAX_ARRAY_LENGTH}")
        return max([current] + [_depth(v, current + 1) for v in value]) if value else current
    return current


def _is_int_cents(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def validate_claim_schema(claim: Any, *, max_depth: int = MAX_NESTING_DEPTH) -> Tuple[bool, str]:
    """Validate minimal claim shape and typing. Returns (ok, reason)."""
    if not isinstance(claim, dict):
        return False, "claim must be a JSON object"
    try:
        d = _depth(claim, 0)
    except ValueError as exc:
        return False, str(exc)
    if d > max_depth:
        return False, f"nesting depth {d} exceeds max {max_depth}"
    # explicit cent typing
    for k, v in claim.items():
        if k in _CENTS_FIELDS:
            if v is None:
                continue
            if not _is_int_cents(v):
                return False, f"{k} must be integer cents (no float/bool/string/NaN)"
            if v < 0:
                return False, f"{k} must be non-negative"
        if k in _DOLLAR_FIELDS and isinstance(v, float):
            # reject binary float dollars (ambiguous); require string/int/Decimal-like string
            return False, f"{k} must not be a binary float; use string decimal"
        if k == "present_disclosures" and v is not None:
            if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
                return False, "present_disclosures must be a list of strings"
    # check nested lists too
    def walk(obj: Any) -> Tuple[bool, str]:
        if isinstance(obj, dict):
            for k, v in obj.items():
                if k in _CENTS_FIELDS and v is not None and not _is_int_cents(v):
                    return False, f"{k} must be integer cents (no float/bool/string/NaN)"
                ok, reason = walk(v)
                if not ok:
                    return ok, reason
        elif isinstance(obj, list):
            if len(obj) > MAX_ARRAY_LENGTH:
                return False, f"array length {len(obj)} exceeds max {MAX_ARRAY_LENGTH}"
            for v in obj:
                ok, reason = walk(v)
                if not ok:
                    return ok, reason
        return True, "ok"
    return walk(claim)


def sanitize_payload(claim: Dict[str, Any]) -> Dict[str, Any]:
    """Minimal sanitization: ensure dict, strip NUL/control chars from string keys/values."""
    if not isinstance(claim, dict):
        raise ValueError("claim must be a dict")

    def clean(v: Any) -> Any:
        if isinstance(v, str):
            return "".join(ch for ch in v if ch == "\n" or ch == "\t" or (ord(ch) >= 32 and ord(ch) != 127))
        if isinstance(v, list):
            return [clean(x) for x in v]
        if isinstance(v, dict):
            return {str(clean(k)): clean(val) for k, val in v.items()}
        return v

    return clean(claim)


def quarantine_record(
    quarantine_path: Path,
    *,
    reason_code: str,
    raw_bytes: bytes,
    received_at: str | None = None,
) -> Dict[str, Any]:
    """Append a quarantine JSONL record (no raw payload persisted)."""
    ts = received_at or datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    rec = {
        "schema_version": "1.0",
        "reason_code": reason_code,
        "byte_len": len(raw_bytes),
        "received_at": ts,
        "sha256": hashlib.sha256(raw_bytes).hexdigest(),
    }
    path = Path(quarantine_path)
    lock_path = Path(str(path) + ".lock")
    if path.is_symlink() or lock_path.is_symlink():
        raise OSError(f"refusing to write symlink quarantine target: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with _locked(lock_path):
        existing = path.read_text(encoding="utf-8") if path.exists() else ""
        # clock anomaly metadata (best-effort, fail-safe: never drops record)
        if existing.strip():
            try:
                last = json.loads(existing.splitlines()[-1])
                prev_ts = last.get("received_at")
                if isinstance(prev_ts, str) and prev_ts > ts:
                    rec["clock_anomaly"] = "BACKWARD_SKEW"
                    rec["prev_received_at"] = prev_ts
            except Exception:
                rec["clock_anomaly"] = "PREV_PARSE_ERROR"
        line = json.dumps(rec, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"
        # atomic whole-file rewrite keeps it simple and safe for small quarantine logs
        atomic_write_text(path, existing + line, mode=0o600)
    return rec
