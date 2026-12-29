import unittest

from wildcards import merkle_vault, selective_disclosure


class TestMerkleVaultBuilder(unittest.TestCase):
    def test_build_bundle_validates(self):
        leaves = [
            {"schema": "kh.vault.leaf.v1", "leaf_index": i, "cpt_code": f"9921{i}", "billed_cents": 1000 + i}
            for i in range(5)
        ]
        bundle = merkle_vault.build_selective_disclosure_bundle(
            vault_id="vault_test",
            leaves=leaves,
            disclose_indexes=[2],
            checkpoint_seq=7,
            redacted_refs=[{"leaf_index": 0, "leaf_hash": merkle_vault.hash_leaf(leaves[0]).hex(), "tombstone_ref": "REDACTED"}],
            consistency_from_size=3,
        )
        verified = selective_disclosure.validate_selective_disclosure_bundle(bundle, require_consistency_proof=True)
        self.assertEqual(verified.tree_size, 5)
        self.assertEqual(verified.disclosures[0].leaf_index, 2)
        self.assertEqual(verified.merkle_root.hex(), bundle["checkpoint"]["merkle_root"])

    def test_builder_rejects_bad_index(self):
        leaves = [{"schema": "kh.vault.leaf.v1", "leaf_index": 0}]
        with self.assertRaises(ValueError):
            merkle_vault.build_selective_disclosure_bundle(vault_id="v", leaves=leaves, disclose_indexes=[2])


if __name__ == "__main__":
    unittest.main()
