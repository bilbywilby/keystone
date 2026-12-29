from __future__ import annotations

import hashlib
import json
from typing import Any


def _canonical_json(payload: Any) -> bytes:
    return (json.dumps(payload, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_hash_chain(entries: list[dict[str, object]], prev_hash: str = "GENESIS") -> list[dict[str, str]]:
    chain: list[dict[str, str]] = []
    cursor = prev_hash
    for idx, entry in enumerate(entries):
        digest = _sha256_bytes(cursor.encode("utf-8") + _canonical_json(entry))
        chain.append({"seq": str(idx), "prev": cursor, "hash": digest})
        cursor = digest
    return chain


def verify_hash_chain(chain: list[dict[str, str]], entries: list[dict[str, object]], genesis: str = "GENESIS") -> bool:
    if len(chain) != len(entries):
        return False
    expected = build_hash_chain(entries, prev_hash=genesis)
    return chain == expected
