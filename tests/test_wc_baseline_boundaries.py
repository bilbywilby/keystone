import unittest
from datetime import date

from wildcards.wc02_reconcile_graph import reconcile_claim_eob
from wildcards.wc03_statutory_clock import evaluate_clocks


class WcStatutoryClockTests(unittest.TestCase):
    def test_rejects_negative_toll_days(self):
        with self.assertRaises(ValueError):
            evaluate_clocks(date(2026, 1, 1), date(2026, 1, 2), toll_days=-1)

    def test_appeal_due_and_sol_are_deterministic(self):
        out = evaluate_clocks(date(2026, 1, 1), date(2026, 6, 1), toll_days=10)
        self.assertEqual(out["appeal_due"], "2026-07-10")
        self.assertEqual(out["pa_sol_due"], "2030-01-11")
        self.assertFalse(out["pa_sol_expired"])
        self.assertEqual(out["appeal_days_remaining"], 39)

    def test_sol_expired_when_as_of_after_due(self):
        out = evaluate_clocks(date(2020, 1, 1), date(2026, 1, 1), toll_days=0)
        self.assertTrue(out["pa_sol_expired"])

    def test_as_of_on_due_date_not_expired(self):
        out = evaluate_clocks(date(2022, 1, 1), date(2026, 1, 1), toll_days=0)
        self.assertEqual(out["pa_sol_due"], "2026-01-01")
        self.assertFalse(out["pa_sol_expired"])


class WcReconcileGraphTests(unittest.TestCase):
    def test_detects_conflicts(self):
        lines = [
            {"cpt": "99213", "billed_cents": 1000, "allowed_cents": 1200, "adjustment_code": "CO45", "vob_status": "UNVERIFIED_CONTRACT_TERM"},
            {"cpt": "99213", "billed_cents": 900, "allowed_cents": 800, "adjustment_code": "CO45", "vob_status": "VERIFIED"},
        ]
        out = reconcile_claim_eob(lines)
        reasons = {c["reason"] for c in out["conflicts"]}
        self.assertIn("allowed_exceeds_billed", reasons)
        self.assertIn("unverified_vob_term", reasons)
        self.assertIn("duplicate_cpt_billed_mismatch", reasons)
        self.assertEqual(out["nodes"], 2)

    def test_clean_lines_have_no_conflicts(self):
        out = reconcile_claim_eob([
            {"cpt": "99213", "billed_cents": 1000, "allowed_cents": 800, "adjustment_code": "PR1", "vob_status": "VERIFIED"}
        ])
        self.assertEqual(out["conflicts"], [])
        self.assertEqual(len(out["edges"]), 1)

    def test_empty_input_is_deterministic(self):
        self.assertEqual(reconcile_claim_eob([]), {"nodes": 0, "edges": [], "conflicts": []})


if __name__ == "__main__":
    unittest.main()
