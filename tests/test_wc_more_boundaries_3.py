import unittest

from wildcards.wc06_oon_sb1071 import simulate_oon_exposure
from wildcards.wc09_gatekeeper import lint_report_text


class WcOonExposureTests(unittest.TestCase):
    def test_rejects_negative_amounts(self):
        with self.assertRaises(ValueError):
            simulate_oon_exposure(-1, 0, 0)

    def test_cap_and_disputable_delta(self):
        out = simulate_oon_exposure(50000, 20000, 15000, sb1071_cap_cents=10000)
        self.assertEqual(out["nsa_balance_bill_cents"], 15000)
        self.assertEqual(out["protected_liability_cents"], 10000)
        self.assertEqual(out["disputable_delta_cents"], 5000)

    def test_act252_disclosure_zeroes_balance_bill(self):
        out = simulate_oon_exposure(50000, 20000, 15000, has_act252_disclosure=True)
        self.assertEqual(out["nsa_balance_bill_cents"], 0)
        self.assertEqual(out["disputable_delta_cents"], 0)


class WcGatekeeperTests(unittest.TestCase):
    def test_flags_forbidden_phrase_and_small_cohort(self):
        out = lint_report_text("This is a fraudulent scheme", cohort_size=2, min_k=5)
        self.assertFalse(out["passed"])
        self.assertIn("fraudulent scheme", out["legal_hits"])
        self.assertTrue(out["disclosure_violation"])

    def test_clean_text_passes(self):
        out = lint_report_text("Disputing coding variance under PA rules.", cohort_size=5)
        self.assertTrue(out["passed"])


if __name__ == "__main__":
    unittest.main()
