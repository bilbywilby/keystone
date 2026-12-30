import unittest

from wildcards.gfe_drift_engine import evaluate_gfe_drift, PPDR_THRESHOLD_CENTS


class TestGfeDriftEngine(unittest.TestCase):
    def test_flags_ppdr_threshold_and_window(self):
        out = evaluate_gfe_drift(
            gfe_lines=[{"code": "99213", "cents": 10000}, {"code": "71046", "cents": 5000}],
            actual_lines=[{"code": "99213", "cents": 60000}, {"code": "71046", "cents": 5000}],
            gfe_date="2026-01-01",
            bill_date="2026-01-15",
            as_of="2026-02-01",
        )
        self.assertEqual(out["gfe_total_cents"], 15000)
        self.assertEqual(out["actual_total_cents"], 65000)
        self.assertEqual(out["delta_cents"], 50000)
        self.assertTrue(out["over_threshold"])
        self.assertTrue(out["ppdr_eligible"])
        self.assertIn("PPDR_400_THRESHOLD_MET", out["reason_codes"])
        self.assertEqual(out["deadline"]["ppdr_due_date"], "2026-05-15")
        self.assertEqual(out["deadline"]["days_remaining"], 103)

    def test_below_threshold(self):
        out = evaluate_gfe_drift(
            gfe_lines=[{"code": "99213", "cents": 10000}],
            actual_lines=[{"code": "99213", "cents": 15000}],
        )
        self.assertFalse(out["over_threshold"])
        self.assertIn("OVER_GFE_BELOW_PPDR_THRESHOLD", out["reason_codes"])


if __name__ == "__main__":
    unittest.main()
