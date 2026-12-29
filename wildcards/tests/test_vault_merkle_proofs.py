import hashlib
import json
import unittest
from dataclasses import dataclass

LEAF_PREFIX = b"\x00"
NODE_PREFIX = b"\x01"


def canonical_json_bytes(obj: object) -> bytes:
    """Deterministic UTF-8 JSON bytes for vault payloads."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def hash_leaf(payload: bytes | dict) -> bytes:
    """RFC 6962 leaf hash: SHA256(0x00 || data)."""
    raw = payload if isinstance(payload, bytes) else canonical_json_bytes(payload)
    return hashlib.sha256(LEAF_PREFIX + raw).digest()


def hash_node(left: bytes, right: bytes) -> bytes:
    """RFC 6962 interior node hash: SHA256(0x01 || left || right)."""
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


def merkle_tree_hash(leaves: list[bytes]) -> bytes:
    """Compute MTH(leaves) using RFC 6962 split + promote_rightmost odd-node rule."""
    n = len(leaves)
    if n == 0:
        return hashlib.sha256(b"").digest()
    if n == 1:
        if len(leaves[0]) != 32:
            raise ValueError("Leaf digest must be 32 bytes")
        return leaves[0]
    k = _largest_power_of_two_less_than(n)
    return hash_node(merkle_tree_hash(leaves[:k]), merkle_tree_hash(leaves[k:]))


@dataclass(frozen=True)
class InclusionProof:
    leaf_index: int
    tree_size: int
    leaf_hash: bytes
    audit_path: tuple[bytes, ...]


def build_inclusion_proof(leaves: list[bytes], leaf_index: int) -> InclusionProof:
    """Build an RFC 6962 audit path for leaf_index in leaves."""
    tree_size = len(leaves)
    if tree_size == 0 or not (0 <= leaf_index < tree_size):
        raise IndexError("leaf_index out of range")
    leaf_hash = leaves[leaf_index]
    if len(leaf_hash) != 32:
        raise ValueError("Leaf digest must be 32 bytes")

    def _path(index: int, subset: list[bytes]) -> list[bytes]:
        m = len(subset)
        if m == 1:
            return []
        k = _largest_power_of_two_less_than(m)
        if index < k:
            return _path(index, subset[:k]) + [merkle_tree_hash(subset[k:])]
        return _path(index - k, subset[k:]) + [merkle_tree_hash(subset[:k])]

    return InclusionProof(
        leaf_index=leaf_index,
        tree_size=tree_size,
        leaf_hash=leaf_hash,
        audit_path=tuple(_path(leaf_index, leaves)),
    )


def verify_inclusion_proof(proof: InclusionProof, expected_root: bytes) -> bool:
    """Fail-closed verifier for RFC 6962 inclusion proofs."""
    if len(expected_root) != 32 or len(proof.leaf_hash) != 32:
        return False
    if proof.tree_size <= 0 or not (0 <= proof.leaf_index < proof.tree_size):
        return False

    fn = proof.leaf_index
    sn = proof.tree_size - 1
    r = proof.leaf_hash

    for p in proof.audit_path:
        if len(p) != 32:
            return False
        if sn == 0:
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


def build_consistency_proof(leaves: list[bytes], first_size: int, second_size: int) -> ConsistencyProof:
    """Build an RFC 6962 consistency proof between first_size and second_size."""
    if not (0 <= first_size <= second_size <= len(leaves)):
        raise ValueError("Invalid tree sizes for consistency proof")
    if first_size == 0 or first_size == second_size:
        return ConsistencyProof(first_size=first_size, second_size=second_size, proof_hashes=())

    def _subproof(m: int, subset: list[bytes], complete: bool) -> list[bytes]:
        n = len(subset)
        if m == n:
            if complete:
                return []
            return [merkle_tree_hash(subset)]
        k = _largest_power_of_two_less_than(n)
        if m <= k:
            return _subproof(m, subset[:k], complete) + [merkle_tree_hash(subset[k:])]
        return _subproof(m - k, subset[k:], False) + [merkle_tree_hash(subset[:k])]

    hashes = _subproof(first_size, leaves[:second_size], True)
    return ConsistencyProof(
        first_size=first_size,
        second_size=second_size,
        proof_hashes=tuple(hashes),
    )


def verify_consistency_proof(
    proof: ConsistencyProof,
    first_root: bytes,
    second_root: bytes,
) -> bool:
    """Fail-closed RFC 6962 consistency proof verifier (Section 2.1.4)."""
    first = proof.first_size
    second = proof.second_size
    path = proof.proof_hashes

    if first < 0 or second < first:
        return False
    if first == 0:
        return len(path) == 0
    if first == second:
        return len(path) == 0 and first_root == second_root
    if len(first_root) != 32 or len(second_root) != 32:
        return False
    if any(len(h) != 32 for h in path):
        return False

    # If first is an exact power of two, prepend first_root per RFC 6962 Section 2.1.4.
    if (first & (first - 1)) == 0:
        working_path = (first_root,) + path
    else:
        working_path = path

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


class TestKeystoneVaultMerkleProofs(unittest.TestCase):
    def setUp(self) -> None:
        self.leaves = [
            hash_leaf(
                {
                    "schema": "kh.vault.leaf.v1",
                    "leaf_index": i,
                    "cpt_code": f"992{10 + i}",
                    "billed_cents": 15000 + i * 2500,
                }
            )
            for i in range(17)  # Non-power-of-two size exercises promote_rightmost.
        ]

    def test_domain_separation_prevents_leaf_node_collision(self) -> None:
        raw = b"collision-probe"
        leaf_digest = hashlib.sha256(LEAF_PREFIX + raw).digest()
        node_digest = hashlib.sha256(NODE_PREFIX + raw).digest()
        self.assertNotEqual(leaf_digest, node_digest)

    def test_inclusion_proof_roundtrip_all_sizes_and_indices(self) -> None:
        for size in (1, 2, 3, 4, 5, 7, 8, 9, 16, 17):
            subset = self.leaves[:size]
            root = merkle_tree_hash(subset)
            for idx in range(size):
                with self.subTest(size=size, idx=idx):
                    proof = build_inclusion_proof(subset, idx)
                    self.assertTrue(verify_inclusion_proof(proof, root))

    def test_inclusion_proof_rejects_tampered_leaf_root_and_path(self) -> None:
        subset = self.leaves[:13]
        root = merkle_tree_hash(subset)
        proof = build_inclusion_proof(subset, 6)

        tampered_leaf = InclusionProof(
            leaf_index=proof.leaf_index,
            tree_size=proof.tree_size,
            leaf_hash=hash_leaf({"tampered": True}),
            audit_path=proof.audit_path,
        )
        self.assertFalse(verify_inclusion_proof(tampered_leaf, root))

        wrong_root = bytes([root[0] ^ 0xFF]) + root[1:]
        self.assertFalse(verify_inclusion_proof(proof, wrong_root))

        mutated_sibling = bytes([proof.audit_path[0][0] ^ 0x01]) + proof.audit_path[0][1:]
        mutated_proof = InclusionProof(
            leaf_index=proof.leaf_index,
            tree_size=proof.tree_size,
            leaf_hash=proof.leaf_hash,
            audit_path=(mutated_sibling,) + proof.audit_path[1:],
        )
        self.assertFalse(verify_inclusion_proof(mutated_proof, root))

    def test_consistency_proof_roundtrip_power_and_non_power_sizes(self) -> None:
        pairs = [
            (1, 1),
            (1, 2),
            (1, 17),
            (4, 8),
            (4, 17),
            (5, 8),
            (7, 13),
            (8, 16),
            (16, 17),
            (17, 17),
        ]
        for first_size, second_size in pairs:
            with self.subTest(first_size=first_size, second_size=second_size):
                first_root = merkle_tree_hash(self.leaves[:first_size])
                second_root = merkle_tree_hash(self.leaves[:second_size])
                proof = build_consistency_proof(self.leaves, first_size, second_size)
                self.assertTrue(verify_consistency_proof(proof, first_root, second_root))

    def test_consistency_proof_rejects_rewritten_history_and_size_inversion(self) -> None:
        first_root = merkle_tree_hash(self.leaves[:7])
        second_root = merkle_tree_hash(self.leaves[:17])
        proof = build_consistency_proof(self.leaves, 7, 17)

        rewritten_leaves = list(self.leaves)
        rewritten_leaves[2] = hash_leaf({"cpt_code": "99299", "billed_cents": 1})
        rewritten_first_root = merkle_tree_hash(rewritten_leaves[:7])
        self.assertFalse(verify_consistency_proof(proof, rewritten_first_root, second_root))

        inverted = ConsistencyProof(
            first_size=17,
            second_size=7,
            proof_hashes=proof.proof_hashes,
        )
        self.assertFalse(verify_consistency_proof(inverted, second_root, first_root))


if __name__ == "__main__":
    unittest.main()
