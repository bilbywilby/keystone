"""Offline EOB field sanitizer (stdlib-only, fail-closed).

Purpose: remove obvious PHI/PII-like keys before saving/sharing a claim JSON.
Use case: user pastes EOB-like JSON; tool drops blocked keys and returns a clean copy.
"""
from __future__ import annotations
import json

BLOCKED_KEYS = frozenset({"name", "ssn", "dob", "member_id", "address", "phone", "mrn", "email"})

def redact_payload(payload: dict) -> tuple[dict, list[str]]:
    redacted: dict = {}
    blocked: list[str] = []
    for key, val in sorted(payload.items()):
        low = key.lower()
        if any(tok in low for tok in BLOCKED_KEYS):
            blocked.append(key)
            continue
        redacted[key] = val
    return redacted, blocked

if __name__ == "__main__":
    sample = {"claim_code": "CO-16", "member_id": "REDACTED", "allowed_cents": 12500}
    clean, dropped = redact_payload(sample)
    print(json.dumps({"clean": clean, "dropped_keys": dropped}, sort_keys=True))
