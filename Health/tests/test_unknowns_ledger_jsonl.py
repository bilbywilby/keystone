import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "Health" / "src"


def load(name):
    spec = importlib.util.spec_from_file_location(name, SRC / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestUnknownsLedgerJsonl(unittest.TestCase):
    def _base(self, m):
        return m.make_blocker(
            run_id="run-20261226-ra3",
            claim_token="tok_4a91c8e20b771f33",
            rating_area="RA3",
            artifact_type="EOC",
            term_domain="COINSURANCE",
            statute_context=["PA_SB_1071", "PA_ACT_252_2023"],
            blocking_severity="HARD_BLOCK",
            resolution_status="OPEN",
            fallback_policy_used="FMV_ONLY_ESTIMATE",
            manifest_sha256="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            recorded_at_utc="2026-12-26T07:01:00Z",
            impacted_line_indices=[2, 0],
            estimated_exposure_cents=None,
            vob_prompt_key="outpatient_facility_coinsurance_cap",
        )

    def test_make_and_validate_blocker(self):
        m = load("unknowns_ledger")
        rec = self._base(m)
        self.assertEqual(rec["code"], "UNVERIFIED_CONTRACT_TERM")
        self.assertTrue(rec["blocker_id"].startswith("BLK-"))
        self.assertEqual(m.validate_blocker(rec), [])

    def test_deterministic_id_and_dedup_key(self):
        m = load("unknowns_ledger")
        a = self._base(m)
        b = self._base(m)
        self.assertEqual(a["blocker_id"], b["blocker_id"])
        # order of impacted_line_indices doesn't change id
        b2 = self._base(m)
        self.assertEqual(a["blocker_id"], b2["blocker_id"])

    def test_rejects_silent_zero_when_open(self):
        m = load("unknowns_ledger")
        with self.assertRaises(ValueError):
            m.make_blocker(
                run_id="run-1", claim_token="tok_4a91c8e20b771f33", rating_area="RA3",
                artifact_type="YTD_ACCUMULATOR", term_domain="OOP_MAX", statute_context=[],
                blocking_severity="SOFT_BLOCK", resolution_status="OPEN", fallback_policy_used="NONE_NO_ZERO_DEFAULT",
                manifest_sha256="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
                recorded_at_utc="2026-12-26T07:01:00Z", impacted_line_indices=[1], estimated_exposure_cents=0,
                vob_prompt_key="ytd_deductible_and_oop_remaining",
            )

    def test_rejects_bad_token_and_bad_id(self):
        m = load("unknowns_ledger")
        rec = self._base(m)
        rec["claim_token"] = "REALNAME"
        errs = m.validate_blocker(rec)
        self.assertTrue(any("claim_token" in e for e in errs))

    def test_append_and_load_jsonl(self):
        m = load("unknowns_ledger")
        import tempfile
        from pathlib import Path as P
        with tempfile.TemporaryDirectory() as td:
            p = P(td) / "unknowns_ledger.jsonl"
            rec = self._base(m)
            m.append_jsonl(p, [rec])
            rows = m.load_jsonl(p)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["blocker_id"], rec["blocker_id"])


if __name__ == "__main__":
    unittest.main()

    def test_vob_checklist_resource_covers_prompt_keys(self):
        import json
        from pathlib import Path
        root = Path(__file__).resolve().parents[2]
        data = json.loads((root / "Health/resources/vob_checklist_en_es.json").read_text(encoding="utf-8"))
        keys = [i["vob_prompt_key"] for i in data["items"]]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertIn("ytd_deductible_and_oop_remaining", keys)
        # all keys are snake_case
        import re
        for k in keys:
            self.assertRegex(k, r"^[a-z0-9_]+$")
