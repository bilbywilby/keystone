"""Fixture-backed golden-matrix tests for denial_sim (stdlib-only)."""

import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURES_DIR = ROOT / "Health" / "fixtures"


def load_denial_sim():
    spec = importlib.util.spec_from_file_location("denial_sim", ROOT / "Health" / "src" / "denial_sim.py")
    if spec is None or spec.loader is None:
        raise RuntimeError("unable to load denial_sim")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


EXPECTED_CODES = {
    "CO-16": "RESUBMIT_MISSING_INFO",
    "CO-197": "APPEAL_AUTH_REVIEW",
    "PR-96": "AUDIT_NONCOVERED_BENEFIT",
    "NSA": "IDR_QPA_CHALLENGE",
    "COB": "RECONCILE_PRIMARY_EOB",
}


class TestDenialSimFixtures(unittest.TestCase):
    def test_all_five_fixtures_present_and_valid(self):
        m = load_denial_sim()
        loaded = m.load_fixtures_by_code(FIXTURES_DIR)
        self.assertEqual(set(loaded.keys()), set(EXPECTED_CODES.keys()))
        for code, outcome in EXPECTED_CODES.items():
            fx = loaded[code]
            self.assertEqual(m.validate_fixture(fx), [])
            self.assertEqual(fx["expected_outcome"], outcome)
            self.assertEqual(fx["currency"], "USD")

    def test_float_cents_rejected(self):
        m = load_denial_sim()
        bad = {
            "schema_version": "1.0", "fixture_id": "bad", "denial_code": "CO-16", "currency": "USD",
            "billed_cents": 10.5, "allowed_cents": 0, "plan_paid_cents": 0, "patient_resp_cents": 0,
            "expected_outcome": "RESUBMIT_MISSING_INFO", "authority_ref": "CARC-CO-16",
            "required_evidence": ["eob_copy"],
        }
        errs = m.validate_fixture(bad)
        self.assertIn("invalid_cents:billed_cents", errs)

    def test_simulation_matches_expected_outcomes(self):
        m = load_denial_sim()
        rows = m.simulate_against_fixtures("keystone-golden-v1", 24, FIXTURES_DIR)
        loaded = m.load_fixtures_by_code(FIXTURES_DIR)
        for row in rows:
            code = row["code"]
            if code in loaded:
                self.assertEqual(row["expected_outcome"], loaded[code]["expected_outcome"])
            else:
                self.assertEqual(row["expected_outcome"], "CLEAN_PASS")


if __name__ == "__main__":
    unittest.main()
