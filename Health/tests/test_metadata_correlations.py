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


class TestMetadataCorrelations(unittest.TestCase):
    def setUp(self):
        self.ul = load("unknowns_ledger")
        self.mc = load("metadata_correlations", deps={"unknowns_ledger": self.ul})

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

    def test_builds_datasets_and_suppresses_small_counts(self):
        blockers = [self._blocker(f"tok_{i:016x}") for i in range(3)]
        denials = [{"denial_code": "CO-16", "claim_token": b["claim_token"]} for b in blockers]
        rep = self.mc.build_correlation_datasets(denials=denials, blockers=blockers, k=5)
        self.assertEqual(rep["status"], "OK")
        names = [d["name"] for d in rep["datasets"]]
        self.assertIn("denial_code__x__artifact_type", names)
        row = rep["datasets"][0]["rows"][0]
        self.assertTrue(row["suppressed"])
        self.assertIsNone(row["cooccurrence_count"])

    def test_unsuppressed_has_metrics(self):
        blockers = [self._blocker(f"tok_{i:016x}") for i in range(6)]
        denials = [{"denial_code": "PR-96", "claim_token": b["claim_token"]} for b in blockers]
        rep = self.mc.build_correlation_datasets(denials=denials, blockers=blockers, k=5)
        # find denial_code x term_domain row
        ds = [d for d in rep["datasets"] if d["name"] == "denial_code__x__term_domain"][0]
        row = [r for r in ds["rows"] if r["left_value"] == "PR-96" and r["right_value"] == "COINSURANCE"][0]
        self.assertEqual(row["cooccurrence_count"], 6)
        self.assertIsNotNone(row["jaccard"])
        self.assertIsNotNone(row["lift"])

    def test_invalid_input_fails_closed(self):
        with self.assertRaises(ValueError):
            self.mc.build_correlation_datasets(denials=[{"denial_code": "CO-16"}], blockers=[{"bad": True}], k=5)


if __name__ == "__main__":
    unittest.main()
