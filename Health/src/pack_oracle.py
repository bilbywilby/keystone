"""Fail-closed quarterly pack diff gate (stdlib-only).

Purpose: summarize pack diff risk and block unsafe/expired allowlist states.
Use case: quarterly MPFS/GPCI/NCCI update review before import.
"""
from __future__ import annotations

def evaluate_pack(pack_id: str, expired_allowlist: bool, added_codes: int, removed_codes: int) -> dict:
    blocked = expired_allowlist or (added_codes < 0) or (removed_codes < 0)
    risk = "BLOCKED" if blocked else ("MEDIUM" if removed_codes > 0 else "LOW")
    return {
        "pack_id": pack_id,
        "allowed": not blocked,
        "risk": risk,
        "net_delta": added_codes - removed_codes,
    }
