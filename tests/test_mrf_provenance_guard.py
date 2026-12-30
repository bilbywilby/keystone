import unittest

from wildcards.wc_api import dispatch


class TestMrfProvenanceGuard(unittest.TestCase):
    def test_quarantines_bad_rows(self):
        out = dispatch("mrf_provenance_guard", {
            "as_of": "2026-12-30",
            "rows": [
                {"npi":"1234567890","code":"99213","cash_cents":10000,"published_at":"2026-01-01","snapshot_sha256":"abc"},
                {"npi":"1234567890","code":"99214","cash_cents":0,"published_at":"2020-01-01"},
                {"code":"99215","cash_cents":5000,"published_at":"2026-01-01","snapshot_sha256":"x","unit":"mg","code_unit":"vial"},
            ]
        })["result"]
        self.assertEqual(out["total_rows"], 3)
        self.assertEqual(out["accepted_count"], 1)
        self.assertEqual(out["quarantined_count"], 2)
        reasons = {r for q in out["quarantined"] for r in q["reasons"]}
        self.assertIn("ZERO_AMOUNT:cash_cents", reasons)
        self.assertIn("STALE_SNAPSHOT", reasons)
        self.assertIn("MISSING_SNAPSHOT_HASH", reasons)
        self.assertIn("UNIT_MISMATCH", reasons)


if __name__ == "__main__":
    unittest.main()
