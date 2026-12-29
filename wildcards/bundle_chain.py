"""#3: HMAC-SHA256 hash-chained receipt over canonical manifest entries (stdlib-only)."""
from __future__ import annotations

import hashlib
import hmac
from typing import Dict, List


def chain_manifest(entries: Dict[str, str], key: bytes) -> Dict[str, object]:
    """Build a hash-chained receipt over sorted (path, sha256) entries.

    entries maps file path -> sha256 hex. The chain links each entry to the
    previous chain hash: payload = "<prev>|<path>|<sha256>".
    """
    chain: List[Dict[str, object]] = []
    prev = ""
    for path in sorted(entries):
        payload = f"{prev}|{path}|{entries[path]}".encode("utf-8")
        digest = hmac.new(key, payload, hashlib.sha256).hexdigest()
        chain.append({"path": path, "sha256": entries[path], "prev": prev, "chain_hash": digest})
        prev = digest
    return {
        "schema_version": "1.0",
        "entries": dict(entries),
        "chain": chain,
        "head": prev,
    }


def verify_chain(receipt: Dict[str, object], key: bytes) -> bool:
    """Recompute the chain from the receipt's entries; True iff it matches."""
    entries = receipt.get("entries")
    if not isinstance(entries, dict):
        return False
    expected = chain_manifest(entries, key)
    return expected.get("head") == receipt.get("head") and expected.get("chain") == receipt.get("chain")
