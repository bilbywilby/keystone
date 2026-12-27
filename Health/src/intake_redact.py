"""Offline EOB field sanitizer (stdlib-only, fail-closed).

Purpose: remove obvious PHI/PII-like keys before saving/sharing a claim JSON.
Use case: user pastes EOB-like JSON; tool drops blocked keys and returns a clean copy.
"""
from __future__ import annotations
import json

BLOCKED_KEYS = frozenset({"name", "ssn", "dob", "member_id", "address", "phone", "mrn", "email"})


def _is_blocked_key(key: str) -> bool:
    low = key.lower()
    return any(tok in low for tok in BLOCKED_KEYS)


def _redact_value(value, *, path: str, blocked: list[str]):
    if isinstance(value, dict):
        return redact_payload(value, _path=path, _blocked=blocked)[0]
    if isinstance(value, list):
        out = []
        for i, item in enumerate(value):
            item_path = f"{path}[{i}]" if path else f"[{i}]"
            out.append(_redact_value(item, path=item_path, blocked=blocked))
        return out
    return value


def redact_payload(payload: dict, *, _path: str = "", _blocked: list[str] | None = None) -> tuple[dict, list[str]]:
    redacted: dict = {}
    blocked: list[str] = [] if _blocked is None else _blocked
    for key, val in sorted(payload.items()):
        key_path = f"{_path}.{key}" if _path else key
        if _is_blocked_key(key):
            blocked.append(key_path)
            continue
        if isinstance(val, (dict, list)):
            redacted[key] = _redact_value(val, path=key_path, blocked=blocked)
        else:
            redacted[key] = val
    return redacted, blocked

if __name__ == "__main__":
    sample = {"claim_code": "CO-16", "member_id": "REDACTED", "allowed_cents": 12500}
    clean, dropped = redact_payload(sample)
    print(json.dumps({"clean": clean, "dropped_keys": dropped}, sort_keys=True))
