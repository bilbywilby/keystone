import copy
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path

from wildcards import selective_disclosure as sdb

LEAF_PREFIX = b"\x00"
NODE_PREFIX = b"\x01"


def _leaf_hash(leaf: dict) -> bytes:
    raw = json.dumps(
        leaf,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(LEAF_PREFIX + raw).digest()


def _node_hash(left: bytes, right: bytes) -> bytes:
    return hashlib.sha256(NODE_PREFIX + left + right).digest()


def _largest_pow2_lt(n: int) -> int:
    k = 1 << (n.bit_length() - 1)
    return k >> 1 if k == n else k


def _mth(hashes: list[bytes]) -> bytes:
    n = len(hashes)
    if n == 1:
        return hashes[0]
    k = _largest_pow2_lt(n)
    return _node_hash(_mth(hashes[:k]), _mth(hashes[k:]))


def _audit_path(hashes: list[bytes], index: int) -> list[dict]:
    def _rec(idx: int, subset: list[bytes], level: int) -> list[dict]:
        m = len(subset)
        if m == 1:
            return []
        k = _largest_pow2_lt(m)
        if idx < k:
            sib = _mth(subset[k:])
            return _rec(idx, subset[:k], level + 1) + [
                {"level": level, "side": "right", "hash": sib.hex()}
            ]
        sib = _mth(subset[:k])
        return _rec(idx - k, subset[k:], level + 1) + [
            {"level": level, "side": "left", "hash": sib.hex()}
        ]

    return _rec(index, hashes, 0)


def _consistency_hashes(hashes: list[bytes], first: int, second: int) -> list[str]:
    if first == 0 or first == second:
        return []

    def _subproof(m: int, subset: list[bytes], complete: bool) -> list[bytes]:
        n = len(subset)
        if m == n:
            return [] if complete else [_mth(subset)]
        k = _largest_pow2_lt(n)
        if m <= k:
            return _subproof(m, subset[:k], complete) + [_mth(subset[k:])]
        return _subproof(m - k, subset[k:], False) + [_mth(subset[:k])]

    return [h.hex() for h in _subproof(first, hashes[:second], True)]


def _make_valid_bundle(
    *,
    tree_size: int = 5,
    disclosed_index: int = 2,
    consistency_from: int | None = 3,
) -> tuple[dict, list[bytes]]:
    leaves = [
        {
            "schema": "kh.vault.leaf.v1",
            "leaf_index": i,
            "cpt_code": f"9921{i}",
            "billed_cents": 12000 + i * 1000,
        }
        for i in range(tree_size)
    ]
    hashes = [_leaf_hash(leaf) for leaf in leaves]
    root = _mth(hashes)
    target_leaf = leaves[disclosed_index]
    target_hash = hashes[disclosed_index]

    bundle = {
        "schema": sdb.SCHEMA_VERSION,
        "vault_id": "vault_kh_pa_test_01",
        "hash_policy": {
            "leaf_prefix_hex": "00",
            "node_prefix_hex": "01",
            "odd_node_rule": "promote_rightmost",
        },
        "checkpoint": {
            "tree_size": tree_size,
            "checkpoint_seq": 9,
            "merkle_root": root.hex(),
            "checkpoint_hash": hashlib.sha256(root).hexdigest(),
        },
        "disclosures": [
            {
                "leaf_index": disclosed_index,
                "leaf": target_leaf,
                "inclusion_proof": {
                    "leaf_hash": target_hash.hex(),
                    "siblings": _audit_path(hashes, disclosed_index),
                },
            }
        ],
        "redacted_refs": [
            {
                "leaf_index": 0,
                "leaf_hash": hashes[0].hex(),
                "tombstone_ref": "OCR_LOW_CONFIDENCE_QUARANTINE",
            }
        ],
    }

    if consistency_from is not None:
        old_root = _mth(hashes[:consistency_from])
        bundle["consistency_proof"] = {
            "from_tree_size": consistency_from,
            "to_tree_size": tree_size,
            "old_root": old_root.hex(),
            "proof_hashes": _consistency_hashes(hashes, consistency_from, tree_size),
        }

    return bundle, hashes


class TestSelectiveDisclosureBundle(unittest.TestCase):
    def test_valid_bundle_validate_and_load_roundtrip(self) -> None:
        bundle, hashes = _make_valid_bundle(tree_size=7, disclosed_index=5, consistency_from=4)
        expected_root = _mth(hashes)

        verified = sdb.validate_selective_disclosure_bundle(
            bundle,
            trusted_checkpoints={9: expected_root},
            require_consistency_proof=True,
        )
        self.assertEqual(verified.vault_id, "vault_kh_pa_test_01")
        self.assertEqual(verified.tree_size, 7)
        self.assertEqual(verified.merkle_root, expected_root)
        self.assertEqual(len(verified.disclosures), 1)
        self.assertEqual(verified.disclosures[0].leaf_index, 5)
        self.assertIsNotNone(verified.consistency_proof)

        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "bundle.json"
            path.write_bytes(json.dumps(bundle).encode("utf-8"))
            loaded = sdb.load_selective_disclosure_bundle(
                path,
                trusted_checkpoints={9: expected_root},
                require_consistency_proof=True,
            )
            self.assertEqual(loaded.merkle_root, expected_root)

    def test_schema_rejections_missing_extra_and_policy(self) -> None:
        base, _ = _make_valid_bundle()

        bad_schema = copy.deepcopy(base)
        bad_schema["schema"] = "kh.vault.selective_disclosure.v0"
        with self.assertRaises(sdb.BundleValidationError):
            sdb.validate_selective_disclosure_bundle(bad_schema)

        extra_key = copy.deepcopy(base)
        extra_key["unexpected"] = 1
        with self.assertRaises(sdb.BundleValidationError):
            sdb.validate_selective_disclosure_bundle(extra_key)

        missing_cp = copy.deepcopy(base)
        del missing_cp["checkpoint"]["checkpoint_hash"]
        with self.assertRaises(sdb.BundleValidationError):
            sdb.validate_selective_disclosure_bundle(missing_cp)

        bad_policy = copy.deepcopy(base)
        bad_policy["hash_policy"]["odd_node_rule"] = "duplicate_last"
        with self.assertRaises(sdb.BundleValidationError):
            sdb.validate_selective_disclosure_bundle(bad_policy)

        no_cp_bundle, _ = _make_valid_bundle(consistency_from=None)
        with self.assertRaises(sdb.BundleValidationError):
            sdb.validate_selective_disclosure_bundle(no_cp_bundle, require_consistency_proof=True)

    def test_bool_as_int_traps_rejected(self) -> None:
        base, _ = _make_valid_bundle()

        mutations = [
            lambda b: b["checkpoint"].__setitem__("tree_size", True),
            lambda b: b["checkpoint"].__setitem__("checkpoint_seq", False),
            lambda b: b["disclosures"][0].__setitem__("leaf_index", True),
            lambda b: b["disclosures"][0]["inclusion_proof"]["siblings"][0].__setitem__("level", False),
            lambda b: b["consistency_proof"].__setitem__("from_tree_size", True),
            lambda b: b["consistency_proof"].__setitem__("to_tree_size", True),
        ]
        for idx, mutate in enumerate(mutations):
            with self.subTest(trap_index=idx):
                candidate = copy.deepcopy(base)
                mutate(candidate)
                with self.assertRaises(sdb.BundleValidationError):
                    sdb.validate_selective_disclosure_bundle(candidate)

    def test_forged_inclusion_and_consistency_proofs_rejected(self) -> None:
        base, hashes = _make_valid_bundle(tree_size=6, disclosed_index=3, consistency_from=4)

        mutated_leaf = copy.deepcopy(base)
        mutated_leaf["disclosures"][0]["leaf"]["billed_cents"] += 1
        with self.assertRaises(sdb.BundleValidationError):
            sdb.validate_selective_disclosure_bundle(mutated_leaf)

        forged_sibling = copy.deepcopy(base)
        sib = forged_sibling["disclosures"][0]["inclusion_proof"]["siblings"][0]
        flipped = f"{int(sib['hash'][:2], 16) ^ 0xFF:02x}" + sib["hash"][2:]
        sib["hash"] = flipped
        with self.assertRaises(sdb.BundleValidationError):
            sdb.validate_selective_disclosure_bundle(forged_sibling)

        wrong_trusted = copy.deepcopy(base)
        wrong_root = bytes([hashes[0][0] ^ 0x01]) + hashes[0][1:]
        with self.assertRaises(sdb.BundleValidationError):
            sdb.validate_selective_disclosure_bundle(wrong_trusted, trusted_checkpoints={9: wrong_root})

        forged_consistency = copy.deepcopy(base)
        old_hex = forged_consistency["consistency_proof"]["old_root"]
        forged_consistency["consistency_proof"]["old_root"] = (
            f"{int(old_hex[:2], 16) ^ 0x80:02x}" + old_hex[2:]
        )
        with self.assertRaises(sdb.BundleValidationError):
            sdb.validate_selective_disclosure_bundle(forged_consistency)

    def test_loader_rejects_malformed_json_oversized_and_symlinks(self) -> None:
        bundle, _ = _make_valid_bundle()
        encoded = json.dumps(bundle).encode("utf-8")

        with tempfile.TemporaryDirectory() as tmpdir:
            bad_json = Path(tmpdir) / "corrupt.json"
            bad_json.write_bytes(b"{not-json")
            with self.assertRaises(sdb.BundleValidationError):
                sdb.load_selective_disclosure_bundle(bad_json)

            oversized = Path(tmpdir) / "big.json"
            oversized.write_bytes(encoded)
            with self.assertRaises(sdb.BundleValidationError):
                sdb.load_selective_disclosure_bundle(oversized, max_bytes=32)

            real_file = Path(tmpdir) / "real.json"
            real_file.write_bytes(encoded)
            link_path = Path(tmpdir) / "link.json"
            try:
                os.symlink(real_file, link_path)
            except (OSError, NotImplementedError):
                self.skipTest("Symlinks not supported in this environment")
            with self.assertRaises(sdb.BundleValidationError):
                sdb.load_selective_disclosure_bundle(link_path)

    def test_duplicate_disclosure_leaf_index_rejected(self) -> None:
        bundle, _ = _make_valid_bundle(tree_size=7, disclosed_index=2, consistency_from=4)
        duplicate_entry = copy.deepcopy(bundle["disclosures"][0])
        bundle["disclosures"].append(duplicate_entry)

        with self.assertRaises(sdb.BundleValidationError):
            sdb.validate_selective_disclosure_bundle(bundle)

    def test_uppercase_or_mixed_hex_digests_rejected(self) -> None:
        base, _ = _make_valid_bundle(tree_size=6, disclosed_index=3, consistency_from=4)

        mutations = [
            lambda b: b["checkpoint"].__setitem__("merkle_root", b["checkpoint"]["merkle_root"].upper()),
            lambda b: b["checkpoint"].__setitem__(
                "checkpoint_hash",
                b["checkpoint"]["checkpoint_hash"][:10].upper() + b["checkpoint"]["checkpoint_hash"][10:],
            ),
            lambda b: b["disclosures"][0]["inclusion_proof"].__setitem__(
                "leaf_hash",
                b["disclosures"][0]["inclusion_proof"]["leaf_hash"].upper(),
            ),
            lambda b: b["disclosures"][0]["inclusion_proof"]["siblings"][0].__setitem__(
                "hash",
                b["disclosures"][0]["inclusion_proof"]["siblings"][0]["hash"].upper(),
            ),
            lambda b: b["redacted_refs"][0].__setitem__("leaf_hash", b["redacted_refs"][0]["leaf_hash"].upper()),
            lambda b: b["consistency_proof"].__setitem__("old_root", b["consistency_proof"]["old_root"].upper()),
            lambda b: b["consistency_proof"]["proof_hashes"].__setitem__(
                0,
                b["consistency_proof"]["proof_hashes"][0].upper(),
            ),
        ]

        for idx, mutate in enumerate(mutations):
            with self.subTest(hex_case_mutation=idx):
                candidate = copy.deepcopy(base)
                mutate(candidate)
                with self.assertRaises(sdb.BundleValidationError):
                    sdb.validate_selective_disclosure_bundle(candidate)

    def test_torn_and_truncated_json_rejected(self) -> None:
        bundle, _ = _make_valid_bundle(tree_size=5, disclosed_index=1, consistency_from=2)
        raw = json.dumps(bundle, separators=(",", ":")).encode("utf-8")

        cut_points = sorted({1, 2, len(raw) // 5, len(raw) // 2, (len(raw) * 4) // 5, len(raw) - 1})
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_root = Path(tmpdir)
            for cut in cut_points:
                torn = raw[:cut]
                with self.subTest(cut_bytes=cut):
                    with self.assertRaises((sdb.BundleValidationError, json.JSONDecodeError, UnicodeDecodeError)):
                        sdb.validate_selective_disclosure_bundle(json.loads(torn.decode("utf-8")))

                    torn_path = tmp_root / f"torn_{cut}.json"
                    torn_path.write_bytes(torn)
                    with self.assertRaises(sdb.BundleValidationError):
                        sdb.load_selective_disclosure_bundle(torn_path)

            utf8_bundle = copy.deepcopy(bundle)
            utf8_bundle["vault_id"] = "vault_pa_ñandú_01"
            utf8_raw = json.dumps(utf8_bundle, ensure_ascii=False).encode("utf-8")
            split_idx = utf8_raw.index("ñ".encode("utf-8")) + 1
            split_path = tmp_root / "torn_utf8.json"
            split_path.write_bytes(utf8_raw[:split_idx])
            with self.assertRaises(sdb.BundleValidationError):
                sdb.load_selective_disclosure_bundle(split_path)

    def test_negative_and_zero_padded_leaf_index_rejected(self) -> None:
        base, _ = _make_valid_bundle(tree_size=5, disclosed_index=2, consistency_from=3)

        object_mutations = [
            ("disclosure_neg", lambda b: b["disclosures"][0].__setitem__("leaf_index", -1)),
            ("disclosure_str_zero_pad", lambda b: b["disclosures"][0].__setitem__("leaf_index", "02")),
            ("disclosure_str_zero", lambda b: b["disclosures"][0].__setitem__("leaf_index", "00")),
            ("inner_leaf_neg", lambda b: b["disclosures"][0]["leaf"].__setitem__("leaf_index", -1)),
            ("inner_leaf_str_pad", lambda b: b["disclosures"][0]["leaf"].__setitem__("leaf_index", "02")),
            ("redacted_neg", lambda b: b["redacted_refs"][0].__setitem__("leaf_index", -1)),
            ("redacted_str_zero_pad", lambda b: b["redacted_refs"][0].__setitem__("leaf_index", "00")),
        ]

        for label, mutate in object_mutations:
            with self.subTest(case=label):
                candidate = copy.deepcopy(base)
                mutate(candidate)
                with self.assertRaises(sdb.BundleValidationError):
                    sdb.validate_selective_disclosure_bundle(candidate)

        raw_json = json.dumps(base).replace('"leaf_index": 2', '"leaf_index": 02', 1)
        with tempfile.TemporaryDirectory() as tmpdir:
            bad_path = Path(tmpdir) / "zero_padded_index.json"
            bad_path.write_text(raw_json, encoding="utf-8")
            with self.assertRaises(sdb.BundleValidationError):
                sdb.load_selective_disclosure_bundle(bad_path)

    def test_tree_size_boundary_leaf_index_across_disclosures_and_redacted_refs(self) -> None:
        tree_size = 5
        base, hashes = _make_valid_bundle(tree_size=tree_size, disclosed_index=4, consistency_from=3)
        root = _mth(hashes)

        verified = sdb.validate_selective_disclosure_bundle(
            base,
            trusted_checkpoints={9: root},
        )
        self.assertEqual(verified.disclosures[0].leaf_index, tree_size - 1)

        for boundary_idx in (tree_size, tree_size + 1):
            with self.subTest(disclosure_boundary=boundary_idx):
                candidate = copy.deepcopy(base)
                candidate["disclosures"][0]["leaf_index"] = boundary_idx
                candidate["disclosures"][0]["leaf"]["leaf_index"] = boundary_idx
                with self.assertRaises(sdb.BundleValidationError):
                    sdb.validate_selective_disclosure_bundle(candidate)

        for boundary_idx in (tree_size - 1, tree_size, tree_size + 1):
            with self.subTest(redacted_boundary=boundary_idx):
                candidate = copy.deepcopy(base)
                candidate["redacted_refs"][0]["leaf_index"] = boundary_idx
                if boundary_idx == tree_size - 1:
                    sdb.validate_selective_disclosure_bundle(candidate)
                else:
                    with self.assertRaises(sdb.BundleValidationError):
                        sdb.validate_selective_disclosure_bundle(candidate)


if __name__ == "__main__":
    unittest.main()
