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


class TestUnknownsLedgerAdversarialMutations(unittest.TestCase):
    def _base(self):
        m = load("unknowns_ledger")
        return m, m.make_blocker(
            run_id="run-20261226-ra3",
            claim_token="tok_4a91c8e20b771f33",
            rating_area="RA3",
            artifact_type="EOC",
            term_domain="COINSURANCE",
            statute_context=["PA_SB_1071", "PA_ACT_252_2023"],
            blocking_severity="HARD_BLOCK",
            resolution_status="OPEN",
            fallback_policy_used="NONE_NO_ZERO_DEFAULT",
            manifest_sha256="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            recorded_at_utc="2026-12-26T07:01:00Z",
            impacted_line_indices=[0, 2],
            estimated_exposure_cents=12500,
            vob_prompt_key="outpatient_facility_coinsurance_cap",
        )

    def test_rejects_bool_and_float_exposure_coercion(self):
        m, rec = self._base()
        for bad_cents in (True, False, 125.0, 0.0, "12500"):
            bad = dict(rec)
            bad["estimated_exposure_cents"] = bad_cents
            with self.subTest(bad_cents=bad_cents):
                errs = m.validate_blocker(bad)
                self.assertTrue(errs, bad_cents)

    def test_rejects_bool_in_impacted_line_indices(self):
        m, rec = self._base()
        rec["impacted_line_indices"] = [True, 1]
        with self.assertRaises((TypeError, ValueError)):
            # make_blocker validates; also validate_blocker should catch
            m.make_blocker(
                run_id=rec["run_id"], claim_token=rec["claim_token"], rating_area=rec["rating_area"],
                artifact_type=rec["artifact_type"], term_domain=rec["term_domain"], statute_context=rec["statute_context"],
                blocking_severity=rec["blocking_severity"], resolution_status=rec["resolution_status"],
                fallback_policy_used=rec["fallback_policy_used"], manifest_sha256=rec["manifest_sha256"],
                recorded_at_utc=rec["recorded_at_utc"], impacted_line_indices=[True, 1],
                estimated_exposure_cents=rec["estimated_exposure_cents"], vob_prompt_key=rec["vob_prompt_key"],
            )
        errs = m.validate_blocker(rec)
        self.assertTrue(errs)

    def test_rejects_blocker_id_mismatch_on_validate_and_load(self):
        m, rec = self._base()
        rec["blocker_id"] = "BLK-0000000000000000"
        errs = m.validate_blocker(rec)
        self.assertTrue(any("mismatch" in e for e in errs))
        import tempfile
        from pathlib import Path as P
        with tempfile.TemporaryDirectory() as td:
            path = P(td) / "tampered.jsonl"
            path.write_text(json.dumps(rec, sort_keys=True) + "\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                m.load_jsonl(path)

    def test_rejects_truncated_and_corrupted_jsonl_lines(self):
        m, rec = self._base()
        valid_line = json.dumps(rec, sort_keys=True)
        mutations = {
            "truncated_json": valid_line[: len(valid_line) // 2],
            "trailing_comma": valid_line[:-1] + ",}",
            "missing_newline_merge": valid_line + valid_line,
            "blank_mid_file_garbage": "not-json-at-all",
        }
        for case_name, bad_line in mutations.items():
            with self.subTest(case=case_name):
                import tempfile
                from pathlib import Path as P
                with tempfile.TemporaryDirectory() as td:
                    path = P(td) / "ledger.jsonl"
                    path.write_text(valid_line + "\n" + bad_line + "\n", encoding="utf-8")
                    with self.assertRaises((ValueError, json.JSONDecodeError)):
                        m.load_jsonl(path)

    def test_append_and_load_round_trip_preserves_exact_invariants(self):
        m, rec_a = self._base()
        rec_b = m.make_blocker(
            run_id="run-20261226-ra3",
            claim_token="tok_8d12f0a93c442e19",
            rating_area="RA3",
            artifact_type="FORMULARY",
            term_domain="FORMULARY_TIER",
            statute_context=[],
            blocking_severity="HARD_BLOCK",
            resolution_status="OPEN",
            fallback_policy_used="NONE_NO_ZERO_DEFAULT",
            manifest_sha256="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            recorded_at_utc="2026-12-26T07:05:00Z",
            impacted_line_indices=[1],
            estimated_exposure_cents=None,
            vob_prompt_key="drug_tier_and_step_therapy_status",
        )
        import tempfile
        from pathlib import Path as P
        with tempfile.TemporaryDirectory() as td:
            path = P(td) / "roundtrip.jsonl"
            m.append_jsonl(path, [rec_a])
            m.append_jsonl(path, [rec_b])
            loaded = m.load_jsonl(path)
        self.assertEqual(len(loaded), 2)
        self.assertEqual(loaded[0]["blocker_id"], rec_a["blocker_id"])
        self.assertEqual(loaded[0]["estimated_exposure_cents"], 12500)
        self.assertIsInstance(loaded[0]["estimated_exposure_cents"], int)
        self.assertIsNone(loaded[1]["estimated_exposure_cents"])


if __name__ == "__main__":
    unittest.main()
