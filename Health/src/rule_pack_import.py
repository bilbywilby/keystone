"""Manifest-verified offline rule pack importer (stdlib-only).

Purpose: verify rule/resource pack bytes before import (hash-checked, offline).
Use case: safely import a new denial-rule/resource pack.
"""
from __future__ import annotations
import hashlib, hmac

def verify_pack_bytes(payload: bytes, expected_sha256: str) -> bool:
    actual = hashlib.sha256(payload).hexdigest()
    return hmac.compare_digest(actual, expected_sha256.lower())
