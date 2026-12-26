import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "Health" / "src"


def load(name, deps=None):
    deps = deps or {}
    for k, v in deps.items():
        sys.modules[k] = v
    spec = importlib.util.spec_from_file_location(name, SRC / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


class TestVoBPromptGenerator(unittest.TestCase):
    def setUp(self):
        self.ul = load("unknowns_ledger")
        self.pg = load("vob_prompt_generator", deps={"unknowns_ledger": self.ul})

    def _blocker(self, **kw):
        defaults = dict(
            run_id="run-20261226-ra3", claim_token="tok_4a91c8e20b771f33", rating_area="RA3",
            artifact_type="EOC", term_domain="COINSURANCE", statute_context=["PA_SB_1071"],
            blocking_severity="HARD_BLOCK", resolution_status="OPEN", fallback_policy_used="NONE_NO_ZERO_DEFAULT",
            manifest_sha256="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            recorded_at_utc="2026-12-26T07:01:00Z", impacted_line_indices=[0], estimated_exposure_cents=None,
            vob_prompt_key="outpatient_facility_coinsurance_cap",
        )
        defaults.update(kw)
        return self.ul.make_blocker(**defaults)

    def test_groups_and_sums_known_exposure(self):
        b1 = self._blocker(estimated_exposure_cents=12500, impacted_line_indices=[2, 0])
        b2 = self._blocker(claim_token="tok_8d12f0a93c442e19", estimated_exposure_cents=5000, impacted_line_indices=[1])
        sheets = self.pg.build_vob_prompt_sheets([b2, b1])
        self.assertEqual(len(sheets), 1)
        s = sheets[0]
        self.assertEqual(s.total_known_exposure_cents, 17500)
        self.assertEqual(s.to_dict()["total_known_exposure_usd"], "175.00")
        self.assertEqual(s.impacted_line_indices, (0, 1, 2))
        self.assertEqual(s.claim_tokens, tuple(sorted([b1["claim_token"], b2["claim_token"]])))

    def test_null_exposure_preserved(self):
        b = self._blocker(estimated_exposure_cents=None)
        s = self.pg.build_vob_prompt_sheets([b])[0]
        self.assertTrue(s.has_null_exposure)
        self.assertIn("UNSPECIFIED", s.render_text())

    def test_fallback_key_when_missing_vob_prompt_key(self):
        b = self._blocker(vob_prompt_key=None, artifact_type="YTD_ACCUMULATOR", term_domain="OOP_MAX",
                          blocking_severity="SOFT_BLOCK", fallback_policy_used="NONE_NO_ZERO_DEFAULT")
        s = self.pg.build_vob_prompt_sheets([b])[0]
        self.assertEqual(s.vob_prompt_key, "FALLBACK:YTD_ACCUMULATOR:OOP_MAX")
        self.assertTrue(s.prompt_id.startswith("VOB-"))

    def test_non_open_excluded_by_default(self):
        b = self._blocker()
        resolved = dict(b)
        resolved["resolution_status"] = "VERIFIED_BY_VOB"
        # resolved record is not a valid "make_blocker" OPEN? it's still a structurally valid blocker record except id was made for same key; use make_blocker
        resolved = self.ul.make_blocker(
            run_id="run-20261226-ra3", claim_token="tok_4a91c8e20b771f33", rating_area="RA3",
            artifact_type="EOC", term_domain="COINSURANCE", statute_context=["PA_SB_1071"],
            blocking_severity="HARD_BLOCK", resolution_status="VERIFIED_BY_VOB", fallback_policy_used="NONE_NO_ZERO_DEFAULT",
            manifest_sha256="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            recorded_at_utc="2026-12-26T07:01:00Z", impacted_line_indices=[0], estimated_exposure_cents=None,
            vob_prompt_key="outpatient_facility_coinsurance_cap",
        )
        self.assertEqual(self.pg.build_vob_prompt_sheets([resolved]), [])
        self.assertEqual(len(self.pg.build_vob_prompt_sheets([resolved], include_non_open=True)), 1)

    def test_rejects_invalid_blocker(self):
        bad = self._blocker()
        bad["claim_token"] = "REALNAME"
        with self.assertRaises(self.pg.VoBGeneratorError):
            self.pg.build_vob_prompt_sheets([bad])

    def test_deterministic_prompt_id(self):
        b = self._blocker()
        a = self.pg.build_vob_prompt_sheets([b])[0].prompt_id
        b2 = self._blocker()
        c = self.pg.build_vob_prompt_sheets([b2])[0].prompt_id
        self.assertEqual(a, c)


if __name__ == "__main__":
    unittest.main()
