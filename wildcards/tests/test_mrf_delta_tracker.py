import unittest
from wildcards.wc_api import dispatch


class MRFDeltaTrackerTests(unittest.TestCase):
    def test_flags_cash_below_negotiated_and_fmv(self):
        out = dispatch("mrf_delta_tracker", {
            "baseline_rates": [{"code":"99213","zip":"19103","fmv_cents":12000}],
            "current_snapshot": [
                {"code":"99213","zip":"19103","hospital":"Example Hosp","snapshot_date":"2026-01-01","gross_cents":50000,"cash_cents":8000,"negotiated_cents_min":15000,"negotiated_cents_max":22000},
                {"code":"99213","zip":"19103","hospital":"Example Hosp","snapshot_date":"2026-01-01","gross_cents":30000,"cash_cents":20000,"negotiated_cents_min":15000,"negotiated_cents_max":22000},
            ],
            "top_n": 10,
        })["result"]
        self.assertEqual(out["snapshot_row_count"], 2)
        self.assertGreaterEqual(out["anomaly_count"], 1)
        top = out["top_anomalies"][0]
        self.assertEqual(top["code"], "99213")
        self.assertTrue(top["cite_cash_price"])
        self.assertIn("CASH_BELOW_NEGOTIATED_MIN", top["reasons"])
        self.assertEqual(top["cash_vs_negotiated_min_spread_cents"], 7000)

    def test_delta_vs_previous_snapshot(self):
        out = dispatch("mrf_delta_tracker", {
            "baseline_rates": [],
            "previous_snapshot": [{"code":"71020","zip":"19103","cash_cents":10000}],
            "current_snapshot": [{"code":"71020","zip":"19103","cash_cents":13000,"gross_cents":40000,"negotiated_cents_min":15000}],
        })["result"]
        row = out["top_anomalies"][0]
        self.assertEqual(row["delta_cash_vs_prev_cents"], 3000)


if __name__ == "__main__":
    unittest.main()
