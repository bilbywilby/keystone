"""#W9: Unified append-only evidence/audit trail receipts."""
from __future__ import annotations

from typing import Any, Dict, List

from .evidence_chain import chain_evidence, verify_evidence_chain
from .wc08_vault_sync import build_hash_chain, verify_hash_chain


def append_checkpoint(entries: List[Dict[str, Any]], prev_hash: str = "GENESIS") -> Dict[str, Any]:
    chain = build_hash_chain(entries, prev_hash=prev_hash)
    return {"schema_version": "1.0", "chain": chain, "head": chain[-1]["hash"] if chain else prev_hash, "ok": verify_hash_chain(chain, entries, genesis=prev_hash)}


def build_receipt(items: List[Dict[str, Any]], key: bytes) -> Dict[str, Any]:
    receipt = chain_evidence(items, key)
    receipt["ok"] = verify_evidence_chain(receipt, key)
    return receipt


def verify_receipt(receipt: Dict[str, Any], key: bytes) -> Dict[str, Any]:
    return {"schema_version": "1.0", "ok": verify_evidence_chain(receipt, key)}
