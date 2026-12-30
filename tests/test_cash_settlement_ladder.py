import unittest

from wildcards.cash_settlement_ladder import build_ladder


class TestCashSettlementLadder(unittest.TestCase):
    def test_builds_sorted_anchors_and_prompt_pay(self):
        out = build_ladder(
            billed_cents=50000,
            medicare_cents=12000,
            mrf_p50_cents=20000,
            cash_cents=25000,
            prompt_pay_discount_pct="0.10",
        )
        self.assertEqual(out["billed_cents"], 50000)
        names = [a["name"] for a in out["anchors"]]
        self.assertIn("medicare_fmv_floor", names)
        self.assertIn("prompt_pay_target", names)
        # lowest anchor is medicare 12000, minus 10% = 10800
        prompt = [a for a in out["anchors"] if a["name"] == "prompt_pay_target"][0]
        self.assertEqual(prompt["cents"], 10800)
        self.assertTrue(any("Do not pay disputed balance" in x for x in out["escrow_hold_checklist"]))


if __name__ == "__main__":
    unittest.main()
