import unittest
from wildcards.wc_api import dispatch

class TestSelfPayDisputePpdr(unittest.TestCase):
    def test_composes_ppdr_eligibility(self):
        out = dispatch("self_pay_dispute_engine", {
            "billed_lines": [{"npi":"1234567890","code":"99213","billed_cents":60000,"units":1}],
            "reference_rows": [{"npi":"1234567890","code":"99213","cash_cents":10000}],
            "gfe_lines": [{"code":"99213","cents":10000}],
            "actual_lines": [{"code":"99213","cents":60000,"provider_id":"prov_a"}],
            "claim_lines": [{"provider_id":"prov_a","cpt_code":"99213","billed_cents":60000}],
            "gfe_items": [{"provider_id":"prov_a","cpt_code":"99213","estimated_cents":10000}],
            "initial_bill_date": "2026-01-01",
            "evaluation_date": "2026-04-01",
        })["result"]
        self.assertIsNotNone(out["gfe_ppdr_eligibility"])
        self.assertTrue(out["gfe_ppdr_eligibility"]["ppdr_eligible"])
        self.assertIn("PPDR_ELIGIBLE_45_CFR_149_620", out["reason_codes"])

if __name__ == "__main__":
    unittest.main()
