import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "Health" / "src"


def load(name, deps=None):
    deps = deps or {}
    for k,v in deps.items(): sys.modules[k]=v
    spec = importlib.util.spec_from_file_location(name, SRC / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name]=mod
    spec.loader.exec_module(mod)
    return mod


class TestDenialBlockerMatrix(unittest.TestCase):
    def setUp(self):
        self.ul = load("unknowns_ledger")
        self.dm = load("denial_blocker_matrix", deps={"unknowns_ledger": self.ul})

    def _blocker(self, claim_token, **kw):
        defaults = dict(
            run_id="run-1", claim_token=claim_token, rating_area="RA3",
            artifact_type="EOC", term_domain="COINSURANCE", statute_context=[],
            blocking_severity="HARD_BLOCK", resolution_status="OPEN", fallback_policy_used="NONE_NO_ZERO_DEFAULT",
            manifest_sha256="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            recorded_at_utc="2026-12-26T07:01:00Z", impacted_line_indices=[0], estimated_exposure_cents=None,
            vob_prompt_key="outpatient_facility_coinsurance_cap",
        )
        defaults.update(kw)
        return self.ul.make_blocker(**defaults)

    def test_suppresses_counts_below_k(self):
        blockers = [self._blocker(f"tok_{i:016x}") for i in range(3)]
        denials = [{"denial_code": "CO-16", "claim_token": b["claim_token"]} for b in blockers]
        rep = self.dm.build_denial_blocker_matrix(denials=denials, blockers=blockers, k=5)
        self.assertEqual(rep["rows"][0]["count"], None)
        self.assertEqual(rep["rows"][0]["count_display"], "<5")
        self.assertTrue(rep["rows"][0]["suppressed"])

    def test_shows_count_at_or_above_k(self):
        blockers = [self._blocker(f"tok_{i:016x}") for i in range(5)]
        denials = [{"denial_code": "CO-16", "claim_token": b["claim_token"]} for b in blockers]
        rep = self.dm.build_denial_blocker_matrix(denials=denials, blockers=blockers, k=5)
        self.assertEqual(rep["rows"][0]["count"], 5)
        self.assertFalse(rep["rows"][0]["suppressed"])

    def test_invalid_blocker_fails_closed(self):
        with self.assertRaises(ValueError):
            self.dm.build_denial_blocker_matrix(denials=[], blockers=[{"bad": True}], k=5)


if __name__ == "__main__":
    unittest.main()
