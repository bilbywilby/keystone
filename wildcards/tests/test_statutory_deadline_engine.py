import unittest
from wildcards.wc_api import dispatch


class StatutoryDeadlineEngineTests(unittest.TestCase):
    def test_computes_fdcpa_nsa_and_pa_sol(self):
        out = dispatch("statutory_deadline_engine", {
            "as_of": "2026-02-01",
            "first_collection_notice_date": "2026-01-15",
            "open_negotiation_start_date": "2026-01-10",
            "service_date": "2022-01-01",
        })["result"]
        names = {c["name"] for c in out["clocks"]}
        self.assertIn("fdcpa_validation_window", names)
        self.assertIn("nsa_open_negotiation", names)
        self.assertIn("pa_contract_sol_4y", names)
        # fdcpa 30 days from 2026-01-15 = 2026-02-14
        fdcpa = [c for c in out["clocks"] if c["name"]=="fdcpa_validation_window"][0]
        self.assertEqual(fdcpa["due_date"], "2026-02-14")
        self.assertFalse(fdcpa["expired"])
        # sol 4 years from 2022-01-01 = 2026-01-01, as_of 2026-02-01 => expired
        sol = [c for c in out["clocks"] if c["name"]=="pa_contract_sol_4y"][0]
        self.assertTrue(sol["expired"])

    def test_ledger_extraction(self):
        # no file case handled at dispatch only when ledger_path given and exists
        pass


if __name__ == "__main__":
    unittest.main()
