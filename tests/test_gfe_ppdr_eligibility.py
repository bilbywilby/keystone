import unittest

from wildcards.wc_api import dispatch, SUPPORTED_ACTIONS
from wildcards.action_registry import ACTION_METADATA


class TestGfePpdrEligibility(unittest.TestCase):
    def test_threshold_and_120_day_window(self):
        out = dispatch("gfe_ppdr_eligibility", {
            "claim_lines": [{"provider_id": "prov_a", "cpt_code": "27447", "billed_cents": 150000}],
            "gfe_items": [{"provider_id": "prov_a", "cpt_code": "27447", "estimated_cents": 100000}],
            "initial_bill_date": "2026-01-01",
            "evaluation_date": "2026-05-01",
        })["result"]
        self.assertTrue(out["ppdr_eligible"])
        self.assertEqual(out["providers"]["prov_a"]["filing_window"]["status"], "WITHIN_WINDOW")
        self.assertEqual(out["providers"]["prov_a"]["filing_window"]["days_remaining"], 0)

        expired = dispatch("gfe_ppdr_eligibility", {
            "claim_lines": [{"provider_id": "prov_a", "cpt_code": "27447", "billed_cents": 150000}],
            "gfe_items": [{"provider_id": "prov_a", "cpt_code": "27447", "estimated_cents": 100000}],
            "initial_bill_date": "2026-01-01",
            "evaluation_date": "2026-05-02",
        })["result"]
        self.assertFalse(expired["ppdr_eligible"])
        self.assertEqual(expired["providers"]["prov_a"]["filing_window"]["status"], "EXPIRED")

    def test_no_cross_provider_pooling(self):
        out = dispatch("gfe_ppdr_eligibility", {
            "claim_lines": [
                {"provider_id": "prov_a", "cpt_code": "99214", "billed_cents": 35000},
                {"provider_id": "prov_b", "cpt_code": "45378", "billed_cents": 35000},
            ],
            "gfe_items": [
                {"provider_id": "prov_a", "cpt_code": "99214", "estimated_cents": 10000},
                {"provider_id": "prov_b", "cpt_code": "45378", "estimated_cents": 10000},
            ],
        })["result"]
        self.assertEqual(out["delta_cents"], 50000)
        self.assertFalse(out["ppdr_eligible"])

    def test_registered(self):
        self.assertIn("gfe_ppdr_eligibility", SUPPORTED_ACTIONS)
        self.assertIn("45 C.F.R. § 149.620", ACTION_METADATA["gfe_ppdr_eligibility"]["en"]["statute_refs"])


if __name__ == "__main__":
    unittest.main()
