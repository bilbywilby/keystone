import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "Health" / "src"


def load(name):
    spec = importlib.util.spec_from_file_location(name, SRC / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestUnknownsLedgerWildcards(unittest.TestCase):
    def setUp(self):
        self.ul = load("unknowns_ledger")
        # vob_prompt_synth imports unknowns_ledger by name; ensure importable
        import sys
        sys.modules["unknowns_ledger"] = self.ul
        self.vs = load("vob_prompt_synth")

    def _blocker(self, **overrides):
        b = self.ul.make_blocker(
            run_id="run-20261226-ra3", claim_token="tok_4a91c8e20b771f33", rating_area="RA3",
            artifact_type="EOC", term_domain="COINSURANCE", statute_context=["PA_SB_1071"],
            blocking_severity="HARD_BLOCK", resolution_status="OPEN", fallback_policy_used="NONE_NO_ZERO_DEFAULT",
            manifest_sha256="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            recorded_at_utc="2026-12-26T07:01:00Z", impacted_line_indices=[0], estimated_exposure_cents=None,
            vob_prompt_key="outpatient_facility_coinsurance_cap",
        )
        b.update(overrides)
        return b

    def test_gate_unresolved_hard_blocks(self):
        b = self._blocker()
        self.assertEqual(len(self.ul.unresolved_hard_blocks([b])), 1)
        b2 = self._blocker()
        b2["resolution_status"] = "VERIFIED_BY_VOB"
        # blocker_id no longer matches (status not in id) but validate doesn't check status; make via proper path
        b2 = self.ul.make_blocker(
            run_id="run-20261226-ra3", claim_token="tok_4a91c8e20b771f33", rating_area="RA3",
            artifact_type="EOC", term_domain="COINSURANCE", statute_context=["PA_SB_1071"],
            blocking_severity="HARD_BLOCK", resolution_status="VERIFIED_BY_VOB", fallback_policy_used="NONE_NO_ZERO_DEFAULT",
            manifest_sha256="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            recorded_at_utc="2026-12-26T07:01:00Z", impacted_line_indices=[0], estimated_exposure_cents=None,
            vob_prompt_key="outpatient_facility_coinsurance_cap",
        )
        self.assertEqual(self.ul.unresolved_hard_blocks([b2]), [])

    def test_compact_jsonl_atomic_split(self):
        b_open = self._blocker()
        b_res = self.ul.make_blocker(
            run_id="run-20261226-ra3", claim_token="tok_8d12f0a93c442e19", rating_area="RA3",
            artifact_type="SBC", term_domain="COPAY", statute_context=[],
            blocking_severity="SOFT_BLOCK", resolution_status="VERIFIED_BY_VOB", fallback_policy_used="NONE_NO_ZERO_DEFAULT",
            manifest_sha256="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            recorded_at_utc="2026-12-26T07:01:00Z", impacted_line_indices=[1], estimated_exposure_cents=None,
            vob_prompt_key="copay_vs_coinsurance_pos_trigger",
        )
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            src = td / "unknowns.jsonl"
            src.write_text(json.dumps(b_open, sort_keys=True) + "\n" + json.dumps(b_res, sort_keys=True) + "\n", encoding="utf-8")
            open_out = td / "open.jsonl"
            resolved_out = td / "resolved.jsonl"
            counts = self.ul.compact_jsonl(source=src, open_out=open_out, resolved_out=resolved_out)
            self.assertEqual(counts, {"open": 1, "resolved": 1})
            self.assertEqual(len(self.ul.load_jsonl(open_out)), 1)
            self.assertEqual(len(self.ul.load_jsonl(resolved_out)), 1)

    def test_compact_refuses_symlink_source(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            real = td / "real.jsonl"
            real.write_text("", encoding="utf-8")
            link = td / "link.jsonl"
            try:
                link.symlink_to(real)
            except OSError:
                self.skipTest("symlinks not supported")
            with self.assertRaises(ValueError):
                self.ul.compact_jsonl(source=link, open_out=td/"o.jsonl", resolved_out=td/"r.jsonl")

    def test_vob_prompt_synthesizer_groups_open_blockers(self):
        b = self._blocker()
        checklist = {"outpatient_facility_coinsurance_cap": {"en": "Ask EN", "es": "Ask ES", "evidence": ["ref_number"]}}
        plan = self.vs.synthesize_vob_prompts([b], checklist)
        self.assertEqual(plan["status"], "BLOCKED")
        self.assertEqual(plan["unresolved_hard_block_count"], 1)
        self.assertEqual(plan["items"][0]["prompt_es"], "Ask ES")
        self.assertEqual(plan["items"][0]["blocker_ids"], [b["blocker_id"]])

    def test_adversarial_mutations_rejected(self):
        b = self._blocker()
        # bool/float exposure
        bad = dict(b); bad["estimated_exposure_cents"] = True
        self.assertTrue(self.ul.validate_blocker(bad))
        bad = dict(b); bad["estimated_exposure_cents"] = 1.5
        self.assertTrue(self.ul.validate_blocker(bad))
        # extra unknown enum
        bad = dict(b); bad["artifact_type"] = "EOB"
        self.assertTrue(self.ul.validate_blocker(bad))
        # tampered blocker_id
        bad = dict(b); bad["blocker_id"] = "BLK-AAAAAAAAAAAAAAAA"
        self.assertTrue(any("mismatch" in e for e in self.ul.validate_blocker(bad)))
        # negative index
        bad = dict(b); bad["impacted_line_indices"] = [-1]
        self.assertTrue(self.ul.validate_blocker(bad))

    def test_load_jsonl_rejects_malformed_line(self):
        b = self._blocker()
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad.jsonl"
            p.write_text(json.dumps(b, sort_keys=True) + "\n{not json}\n", encoding="utf-8")
            with self.assertRaises(Exception):
                self.ul.load_jsonl(p)

    def test_exposure_bounds_report_no_guessing(self):
        b1 = self._blocker()
        b1["estimated_exposure_cents"] = None
        b2 = self.ul.make_blocker(
            run_id="run-20261226-ra3", claim_token="tok_8d12f0a93c442e19", rating_area="RA3",
            artifact_type="FEE_SCHEDULE", term_domain="IN_NETWORK_STATUS", statute_context=[],
            blocking_severity="SOFT_BLOCK", resolution_status="OPEN", fallback_policy_used="NONE_NO_ZERO_DEFAULT",
            manifest_sha256="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            recorded_at_utc="2026-12-26T07:01:00Z", impacted_line_indices=[1], estimated_exposure_cents=145000,
            vob_prompt_key="network_status_by_npi_and_tin",
        )
        rep = self.ul.exposure_bounds_report([b1, b2])
        self.assertEqual(rep["min_exposure_cents"], 145000)
        self.assertIsNone(rep["max_exposure_cents"])
        self.assertTrue(rep["max_exposure_is_unknown"])
        rep2 = self.ul.exposure_bounds_report([b2])
        self.assertEqual(rep2["max_exposure_cents"], 145000)
        self.assertFalse(rep2["max_exposure_is_unknown"])



if __name__ == "__main__":
    unittest.main()
