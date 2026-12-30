import unittest
from wildcards.wc_api import dispatch

class TestSplitBillReconciler(unittest.TestCase):
    def test_flags_unquoted_ancillary(self):
        out = dispatch("split_bill_reconciler", {
            "gfe_lines": [{"dos":"2026-01-01","facility_npi":"1234567890","code":"99213","cents":10000}],
            "invoices": [
                {"dos":"2026-01-01","facility_npi":"1234567890","provider_type":"anesthesia","lines":[{"code":"99213","cents":10000},{"code":"00300","cents":25000}]}
            ]
        })["result"]
        self.assertEqual(out["unquoted_line_count"], 1)
        self.assertEqual(out["unquoted_total_cents"], 25000)
        self.assertEqual(out["findings"][0]["reason_code"], "UNQUOTED_ANCILLARY_CHARGE")

if __name__ == "__main__":
    unittest.main()
