import unittest
from wildcards.wc_api import dispatch, SUPPORTED_ACTIONS
from wildcards.action_registry import ACTION_METADATA


class TestInstallmentPlanMatrix(unittest.TestCase):
    def test_registered(self):
        self.assertIn("installment_plan_matrix", SUPPORTED_ACTIONS)
        self.assertIn("installment_plan_matrix", ACTION_METADATA)

    def test_sums_and_remainder(self):
        out = dispatch("installment_plan_matrix", {"balance_cents": 10001, "months_options":[3,6]})["result"]
        p3 = out["plans"][0]
        self.assertEqual(sum(p3["payments_cents"]), 10001)
        self.assertEqual(p3["total_cents"], 10001)
        self.assertEqual(p3["payments_cents"], [3333,3333,3335])

    def test_rejects_bool(self):
        with self.assertRaises(Exception):
            dispatch("installment_plan_matrix", {"balance_cents": True})


if __name__ == "__main__":
    unittest.main()
