import unittest

from wildcards.wc01_fee_diff import FeeRow, diff_fee_pack
from wildcards.wc05_redaction_diffs import scrub_records
from wildcards.wc08_vault_sync import build_hash_chain, verify_hash_chain


class WcFeeDiffTests(unittest.TestCase):
    def test_detects_added_removed_and_changed(self):
        out = diff_fee_pack(
            [FeeRow("99213", 1000, ""), FeeRow("99214", 2000, "")],
            [FeeRow("99213", 1100, "Y"), FeeRow("99215", 3000, "")],
        )
        self.assertEqual(out["added"], [{"code": "99215", "rate_cents": 3000}])
        self.assertEqual(out["removed"], [{"code": "99214", "rate_cents": 2000}])
        self.assertEqual(out["changed"], [{"code": "99213", "delta_cents": 100, "ptp_changed": True}])

    def test_no_change_is_empty(self):
        rows = [FeeRow("A", 1, "X")]
        self.assertEqual(diff_fee_pack(rows, rows), {"added": [], "removed": [], "changed": []})


class WcRedactionDiffsTests(unittest.TestCase):
    def test_requires_min_salt_length(self):
        with self.assertRaises(ValueError):
            scrub_records([{"ssn": "1"}], b"short")

    def test_redacts_sensitive_keys_and_counts(self):
        out = scrub_records(
            [{"member_id": "M1", "ssn": "123-45-6789", "name": "Jane", "dob": "2000-01-01", "note": "ok"}],
            b"0123456789abcdef",
            min_cohort_k=2,
        )
        rec = out["records"][0]
        self.assertTrue(rec["ssn"].startswith("HMAC_"))
        self.assertNotIn("123-45-6789", rec["ssn"])
        self.assertEqual(rec["note"], "ok")
        self.assertEqual(out["redaction_counts"]["ssn"], 1)
        self.assertFalse(out["k_anonymous_ok"])
        self.assertEqual(out["cohort_size"], 1)

    def test_empty_sensitive_value_not_tokenized(self):
        out = scrub_records([{"ssn": "", "name": "x"}], b"0123456789abcdef")
        self.assertEqual(out["records"][0]["ssn"], "")
        self.assertEqual(out["redaction_counts"]["ssn"], 0)


class WcVaultSyncTests(unittest.TestCase):
    def test_build_and_verify_chain(self):
        entries = [{"id": "a", "v": 1}, {"id": "b", "v": 2}]
        chain = build_hash_chain(entries)
        self.assertTrue(verify_hash_chain(chain, entries))
        self.assertEqual(chain[0]["prev"], "GENESIS")
        self.assertEqual(chain[1]["prev"], chain[0]["hash"])

    def test_verify_fails_on_tamper_or_length_mismatch(self):
        entries = [{"id": "a"}]
        chain = build_hash_chain(entries)
        tampered = [dict(chain[0], hash="0" * 64)]
        self.assertFalse(verify_hash_chain(tampered, entries))
        self.assertFalse(verify_hash_chain(chain, entries + [{"id": "b"}]))
        self.assertFalse(verify_hash_chain(chain, entries, genesis="OTHER"))


if __name__ == "__main__":
    unittest.main()
