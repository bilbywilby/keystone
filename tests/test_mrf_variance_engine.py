import unittest

from wildcards.mrf_variance_engine import evaluate_variance


class TestMrfVarianceEngine(unittest.TestCase):
    def test_flags_over_10pct_band(self):
        out = evaluate_variance(
            billed_lines=[
                {"npi": "1234567890", "code": "99213", "billed_cents": 20000, "units": 1},
                {"npi": "1234567890", "code": "71046", "billed_cents": 5000, "units": 1},
            ],
            reference_rows=[
                {"npi": "1234567890", "code": "99213", "cash_cents": 10000, "median_cents": 12000, "p90_cents": 18000},
                {"npi": "1234567890", "code": "71046", "cash_cents": 5000, "median_cents": 6000},
            ],
        )
        self.assertEqual(out["totals"]["over_band"], 1)
        first = out["findings"][0]
        self.assertEqual(first["code"], "99213")
        self.assertEqual(first["status"], "OVER_BAND")
        self.assertIn("OVER_10PCT_BAND", first["reason_codes"])
        self.assertIn("ABOVE_P90", first["reason_codes"])
        # 10% over 10000 = 11000 threshold, billed 20000
        self.assertEqual(first["threshold_unit_cents"], 11000)
        self.assertEqual(first["overage_unit_cents"], 9000)

    def test_missing_reference(self):
        out = evaluate_variance(
            billed_lines=[{"npi": "9999999999", "code": "99213", "billed_cents": 10000}],
            reference_rows=[],
        )
        self.assertEqual(out["totals"]["missing_reference"], 1)
        self.assertEqual(out["findings"][0]["status"], "MISSING_REFERENCE")


if __name__ == "__main__":
    unittest.main()
