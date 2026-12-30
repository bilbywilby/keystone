import unittest

from wildcards.wc_api import dispatch, SUPPORTED_ACTIONS
from wildcards.action_registry import ACTION_METADATA


class TestSelfPayDisputeEngine(unittest.TestCase):
    def test_composes_variance_gfe_and_ladder(self):
        out = dispatch("self_pay_dispute_engine", {
            "billed_lines": [{"npi": "1234567890", "code": "99213", "billed_cents": 60000, "units": 1}],
            "reference_rows": [{"npi": "1234567890", "code": "99213", "cash_cents": 10000}],
            "gfe_lines": [{"code": "99213", "cents": 10000}],
            "actual_lines": [{"code": "99213", "cents": 60000}],
            "bill_date": "2026-01-15",
            "as_of": "2026-02-01",
            "medicare_cents": 8000,
        })
        r = out["result"]
        self.assertEqual(r["engine"], "self_pay_dispute_engine")
        self.assertEqual(r["variance"]["totals"]["over_band"], 1)
        self.assertTrue(r["gfe_drift"]["ppdr_eligible"])
        self.assertIsNotNone(r["settlement_ladder"])
        self.assertIn("OVER_10PCT_BAND", r["reason_codes"])
        self.assertIn("PPDR_400_THRESHOLD_MET", r["reason_codes"])

    def test_registered(self):
        self.assertIn("self_pay_dispute_engine", SUPPORTED_ACTIONS)
        self.assertEqual(ACTION_METADATA["self_pay_dispute_engine"]["en"]["label"], "Self-Pay Dispute Composer")


if __name__ == "__main__":
    unittest.main()
