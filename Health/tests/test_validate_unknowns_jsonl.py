import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "validate_unknowns_jsonl.py"
SRC = ROOT / "Health" / "src"


def load_unknowns():
    spec = importlib.util.spec_from_file_location("unknowns_ledger", SRC / "unknowns_ledger.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _valid(m, **overrides):
    rec = m.make_blocker(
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
        impacted_line_indices=[0, 2],
        estimated_exposure_cents=None,
        vob_prompt_key="outpatient_facility_coinsurance_cap",
    )
    rec.update(overrides)
    return rec


class TestValidateUnknownsJsonl(unittest.TestCase):
    def test_valid_records_pass(self):
        m = load_unknowns()
        rec = _valid(m)
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "unknowns_ledger.jsonl"
            p.write_text(json.dumps(rec, sort_keys=True) + "\n", encoding="utf-8")
            proc = subprocess.run([sys.executable, str(SCRIPT), str(p)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("validated 1 record(s)", proc.stdout)

    def test_no_zero_default_rejected(self):
        m = load_unknowns()
        bad = _valid(m, estimated_exposure_cents=0)
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "unknowns_ledger.jsonl"
            p.write_text(json.dumps(bad, sort_keys=True) + "\n", encoding="utf-8")
            proc = subprocess.run([sys.executable, str(SCRIPT), str(p)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 1)

    def test_duplicate_blocker_id_rejected(self):
        m = load_unknowns()
        rec = _valid(m)
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "unknowns_ledger.jsonl"
            line = json.dumps(rec, sort_keys=True)
            p.write_text(line + "\n" + line + "\n", encoding="utf-8")
            proc = subprocess.run([sys.executable, str(SCRIPT), str(p)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 1)
            self.assertIn("duplicate blocker_id", proc.stderr)

    def test_fail_on_hard_block(self):
        m = load_unknowns()
        rec = _valid(m)
        resolved = _valid(m, resolution_status="VERIFIED_BY_VOB")
        # need new id for resolved? blocker_id depends on key fields; resolution_status not in key
        # so resolved has same id but different status - that's a gate check case; use different key for distinct record
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "unknowns_ledger.jsonl"
            p.write_text(json.dumps(rec, sort_keys=True) + "\n", encoding="utf-8")
            proc = subprocess.run([sys.executable, str(SCRIPT), "--fail-on-hard-block", str(p)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 1)
            self.assertIn("GATE_BLOCKED", proc.stderr)

            # resolved blocker: make a record where blocker_id matches resolved status
            resolved = m.make_blocker(
                run_id="run-20261226-ra3", claim_token="tok_4a91c8e20b771f33", rating_area="RA3",
                artifact_type="EOC", term_domain="COINSURANCE", statute_context=["PA_SB_1071"],
                blocking_severity="HARD_BLOCK", resolution_status="VERIFIED_BY_VOB",
                fallback_policy_used="NONE_NO_ZERO_DEFAULT",
                manifest_sha256="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
                recorded_at_utc="2026-12-26T07:01:00Z", impacted_line_indices=[0, 2], estimated_exposure_cents=None,
                vob_prompt_key="outpatient_facility_coinsurance_cap",
            )
            p.write_text(json.dumps(resolved, sort_keys=True) + "\n", encoding="utf-8")
            proc2 = subprocess.run([sys.executable, str(SCRIPT), "--fail-on-hard-block", str(p)], capture_output=True, text=True)
            self.assertEqual(proc2.returncode, 0, proc2.stdout + proc2.stderr)

    def test_symlink_refused_as_input_error(self):
        m = load_unknowns()
        rec = _valid(m)
        with tempfile.TemporaryDirectory() as td:
            real = Path(td) / "real.jsonl"
            real.write_text(json.dumps(rec, sort_keys=True) + "\n", encoding="utf-8")
            link = Path(td) / "link.jsonl"
            try:
                link.symlink_to(real)
            except OSError:
                self.skipTest("symlinks not supported")
            proc = subprocess.run([sys.executable, str(SCRIPT), str(link)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 2)


if __name__ == "__main__":
    unittest.main()
