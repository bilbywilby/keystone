import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "Health" / "src"


def load(name):
    spec = importlib.util.spec_from_file_location(name, SRC / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestUnknownsAndBunching(unittest.TestCase):
    def test_unknowns_ledger_blocks_missing_terms(self):
        m = load("unknowns_ledger")
        r = m.build_unknowns_ledger({"deductible_remaining_cents": 1000})
        self.assertEqual(r["status"], "BLOCKED")
        self.assertIn("UNVERIFIED_CONTRACT_TERM:oop_remaining_cents", r["blockers"])

    def test_unknowns_ledger_ok_when_complete(self):
        m = load("unknowns_ledger")
        r = m.build_unknowns_ledger({
            "deductible_remaining_cents": 1000, "oop_remaining_cents": 2000,
            "coinsurance_percent": 20, "copay_cents": 0,
        })
        self.assertEqual(r["status"], "OK")
        self.assertEqual(r["blockers"], [])

    def test_benefit_bunching_integer_math(self):
        m = load("benefit_bunching")
        r = m.simulate_timing(allowed_cents=20000, deductible_remaining_cents=5000,
                              oop_remaining_cents=100000, coinsurance_numerator=20, coinsurance_denominator=100)
        now = r["scenario_now"]
        self.assertEqual(now["deductible_applied_cents"], 5000)
        self.assertEqual(now["coinsurance_cents"], 3000)  # 20% of 15000
        self.assertEqual(now["patient_resp_cents"], 8000)
        self.assertEqual(now["plan_paid_cents"], 12000)
        self.assertIsInstance(r["difference_patient_resp_cents"], int)

    def test_benefit_bunching_rejects_float(self):
        m = load("benefit_bunching")
        with self.assertRaises(ValueError):
            m.simulate_timing(allowed_cents=20000.5, deductible_remaining_cents=0,
                              oop_remaining_cents=100, coinsurance_numerator=1, coinsurance_denominator=5)


if __name__ == "__main__":
    unittest.main()
