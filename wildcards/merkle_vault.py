"""Append-only Merkle evidence vault primitives (stdlib-only).

Provides RFC 6962-style hashing, MTH, inclusion/consistency proofs,
and selective-disclosure bundle construction. Storage is append-only
and caller-controlled (atomic writes / flock handled by caller).
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence

LEAF_PREFIX = b"\x00"
NODE_PREFIX = b"\x01"
SCHEMA_BUNDLE = "kh.vault.selective_disclosure.v1"


def canonical_json_bytes(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def hash_leaf(payload: bytes | Dict[str, Any]) -> bytes:
    raw = payload if isinstance(payload, (bytes, bytearray)) else canonical_json_bytes(payload)
    return hashlib.sha256(LEAF_PREFIX + bytes(raw)).digest()


def hash_node(left: bytes, right: bytes) -> bytes:
    if len(left) != 32 or len(right) != 32:
        raise ValueError("Merkle node digests must be exactly 32 bytes")
    return hashlib.sha256(NODE_PREFIX + left + right).digest()


def _largest_power_of_two_less_than(n: int) -> int:
    if n <= 1:
        raise ValueError("n must be > 1")
    k = 1 << (n.bit_length() - 1)
    if k == n:
        k >>= 1
    return k


def merkle_tree_hash(leaves: Sequence[bytes]) -> bytes:
    n = len(leaves)
    if n == 0:
        return hashlib.sha256(b"").digest()
    if n == 1:
        if len(leaves[0]) != 32:
            raise ValueError("Leaf digest must be 32 bytes")
        return bytes(leaves[0])
    k = _largest_power_of_two_less_than(n)
    return hash_node(merkle_tree_hash(leaves[:k]), merkle_tree_hash(leaves[k:]))


@dataclass(frozen=True)
class InclusionProof:
    leaf_index: int
    tree_size: int
    leaf_hash: bytes
    audit_path: tuple[bytes, ...]


def build_inclusion_proof(leaves: Sequence[bytes], leaf_index: int) -> InclusionProof:
    tree_size = len(leaves)
    if tree_size == 0 or not (0 <= leaf_index < tree_size):
        raise IndexError("leaf_index out of range")
    leaf_hash = bytes(leaves[leaf_index])
    if len(leaf_hash) != 32:
        raise ValueError("Leaf digest must be 32 bytes")

    def _path(index: int, subset: Sequence[bytes]) -> List[bytes]:
        m = len(subset)
        if m == 1:
            return []
        k = _largest_power_of_two_less_than(m)
        if index < k:
            return _path(index, subset[:k]) + [merkle_tree_hash(subset[k:])]
        return _path(index - k, subset[k:]) + [merkle_tree_hash(subset[:k])]

    return InclusionProof(leaf_index=leaf_index, tree_size=tree_size, leaf_hash=leaf_hash, audit_path=tuple(_path(leaf_index, leaves)))


def verify_inclusion_proof(proof: InclusionProof, expected_root: bytes) -> bool:
    if len(expected_root) != 32 or len(proof.leaf_hash) != 32:
        return False
    if proof.tree_size <= 0 or not (0 <= proof.leaf_index < proof.tree_size):
        return False
    fn = proof.leaf_index
    sn = proof.tree_size - 1
    r = proof.leaf_hash
    for p in proof.audit_path:
        if len(p) != 32 or sn == 0:
            return False
        if (fn & 1) == 1 or fn == sn:
            r = hash_node(p, r)
            while (fn & 1) == 0 and fn != 0:
                fn >>= 1
                sn >>= 1
        else:
            r = hash_node(r, p)
        fn >>= 1
        sn >>= 1
    return sn == 0 and r == expected_root


@dataclass(frozen=True)
class ConsistencyProof:
    first_size: int
    second_size: int
    proof_hashes: tuple[bytes, ...]


def build_consistency_proof(leaves: Sequence[bytes], first_size: int, second_size: int) -> ConsistencyProof:
    if not (0 <= first_size <= second_size <= len(leaves)):
        raise ValueError("Invalid tree sizes for consistency proof")
    if first_size == 0 or first_size == second_size:
        return ConsistencyProof(first_size=first_size, second_size=second_size, proof_hashes=())

    def _subproof(m: int, subset: Sequence[bytes], complete: bool) -> List[bytes]:
        n = len(subset)
        if m == n:
            return [] if complete else [merkle_tree_hash(subset)]
        k = _largest_power_of_two_less_than(n)
        if m <= k:
            return _subproof(m, subset[:k], complete) + [merkle_tree_hash(subset[k:])]
        return _subproof(m - k, subset[k:], False) + [merkle_tree_hash(subset[:k])]

    return ConsistencyProof(first_size=first_size, second_size=second_size, proof_hashes=tuple(_subproof(first_size, leaves[:second_size], True)))


def verify_consistency_proof(proof: ConsistencyProof, first_root: bytes, second_root: bytes) -> bool:
    first, second, path = proof.first_size, proof.second_size, proof.proof_hashes
    if first < 0 or second < first:
        return False
    if first == 0:
        return len(path) == 0
    if first == second:
        return len(path) == 0 and first_root == second_root
    if len(first_root) != 32 or len(second_root) != 32 or any(len(h) != 32 for h in path):
        return False
    working_path = (first_root,) + path if (first & (first - 1)) == 0 else path
    if not working_path:
        return False
    fn = first - 1
    sn = second - 1
    while (fn & 1) == 1:
        fn >>= 1
        sn >>= 1
    idx = 0
    fr = working_path[idx]
    sr = working_path[idx]
    idx += 1
    if fn == 0:
        fr = first_root
        sr = first_root
    while idx < len(working_path):
        node = working_path[idx]
        idx += 1
        if sn == 0:
            return False
        if (fn & 1) == 1 or fn == sn:
            fr = hash_node(node, fr)
            sr = hash_node(node, sr)
            while (fn & 1) == 0 and fn != 0:
                fn >>= 1
                sn >>= 1
        else:
            sr = hash_node(sr, node)
        fn >>= 1
        sn >>= 1
    return sn == 0 and fr == first_root and sr == second_root


def build_selective_disclosure_bundle(
    *,
    vault_id: str,
    leaves: Sequence[Dict[str, Any]],
    disclose_indexes: Sequence[int],
    checkpoint_seq: int = 0,
    redacted_refs: Optional[List[Dict[str, Any]]] = None,
    consistency_from_size: Optional[int] = None,
) -> Dict[str, Any]:
    """Build a kh.vault.selective_disclosure.v1 bundle from leaf payloads."""
    if not vault_id:
        raise ValueError("vault_id required")
    leaf_hashes = [hash_leaf(l) for l in leaves]
    root = merkle_tree_hash(leaf_hashes)
    tree_size = len(leaves)
    disclosures = []
    seen = set()
    for idx in disclose_indexes:
        if not isinstance(idx, int) or isinstance(idx, bool) or idx < 0 or idx >= tree_size:
            raise ValueError(f"invalid disclosure index: {idx!r}")
        if idx in seen:
            raise ValueError(f"duplicate disclosure index: {idx}")
        seen.add(idx)
        proof = build_inclusion_proof(leaf_hashes, idx)
        disclosures.append({
            "leaf_index": idx,
            "leaf": leaves[idx],
            "inclusion_proof": {
                "leaf_hash": proof.leaf_hash.hex(),
                "siblings": [{"level": i, "side": "unknown", "hash": h.hex()} for i, h in enumerate(proof.audit_path)],
            },
        })
    # fix sibling sides by recomputing with side info
    def _path_with_sides(index: int, subset: Sequence[bytes], level: int = 0):
        m = len(subset)
        if m == 1:
            return []
        k = _largest_power_of_two_less_than(m)
        if index < k:
            return _path_with_sides(index, subset[:k], level + 1) + [{"level": level, "side": "right", "hash": merkle_tree_hash(subset[k:]).hex()}]
        return _path_with_sides(index - k, subset[k:], level + 1) + [{"level": level, "side": "left", "hash": merkle_tree_hash(subset[:k]).hex()}]
    for d in disclosures:
        d["inclusion_proof"]["siblings"] = _path_with_sides(d["leaf_index"], leaf_hashes, 0)

    bundle: Dict[str, Any] = {
        "schema": SCHEMA_BUNDLE,
        "vault_id": vault_id,
        "hash_policy": {"leaf_prefix_hex": "00", "node_prefix_hex": "01", "odd_node_rule": "promote_rightmost"},
        "checkpoint": {
            "tree_size": tree_size,
            "checkpoint_seq": checkpoint_seq,
            "merkle_root": root.hex(),
            "checkpoint_hash": hashlib.sha256(root).hexdigest(),
        },
        "disclosures": disclosures,
    }
    if redacted_refs:
        bundle["redacted_refs"] = redacted_refs
    if consistency_from_size is not None:
        if not (0 <= consistency_from_size <= tree_size):
            raise ValueError("invalid consistency_from_size")
        old_root = merkle_tree_hash(leaf_hashes[:consistency_from_size])
        cp = build_consistency_proof(leaf_hashes, consistency_from_size, tree_size)
        bundle["consistency_proof"] = {
            "from_tree_size": cp.first_size,
            "to_tree_size": cp.second_size,
            "old_root": old_root.hex(),
            "proof_hashes": [h.hex() for h in cp.proof_hashes],
        }
    return bundle
