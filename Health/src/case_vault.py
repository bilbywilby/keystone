"""Append-only hash-chained JSONL case ledger (stdlib-only).

Purpose: local tamper-evident event log for case notes/actions (no PHI required).
Use case: record "called payer", "sent appeal", "received EOB" with verifiable order.
"""
from __future__ import annotations
import hashlib, hmac, json
from pathlib import Path

def append_event(ledger_path: Path, event: dict, prev_hash: str = "GENESIS") -> str:
    record = {"prev_hash": prev_hash, "event": event}
    canonical = json.dumps(record, sort_keys=True, separators=(",", ":")).encode("utf-8")
    entry_hash = hashlib.sha256(canonical).hexdigest()
    line = json.dumps({"hash": entry_hash, **record}, sort_keys=True) + "\n"
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    with ledger_path.open("a", encoding="utf-8") as fh:
        fh.write(line)
    return entry_hash

def verify_ledger(ledger_path: Path) -> bool:
    prev = "GENESIS"
    for raw in ledger_path.read_text(encoding="utf-8").splitlines():
        if not raw.strip():
            continue
        row = json.loads(raw)
        expected_body = {"prev_hash": prev, "event": row["event"]}
        digest = hashlib.sha256(json.dumps(expected_body, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
        if not hmac.compare_digest(digest, row["hash"]):
            return False
        prev = row["hash"]
    return True
