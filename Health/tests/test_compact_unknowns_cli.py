import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "compact_unknowns_ledger.py"
SRC = ROOT / "Health" / "src"


def load_unknowns():
    import importlib.util
    spec = importlib.util.spec_from_file_location("unknowns_ledger", SRC / "unknowns_ledger.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestCompactUnknownsCLI(unittest.TestCase):
    def test_compacts_open_and_resolved(self):
        ul = load_unknowns()
        b_open = ul.make_blocker(
            run_id="run-1", claim_token="tok_4a91c8e20b771f33", rating_area="RA3",
            artifact_type="EOC", term_domain="COINSURANCE", statute_context=[],
            blocking_severity="HARD_BLOCK", resolution_status="OPEN", fallback_policy_used="NONE_NO_ZERO_DEFAULT",
            manifest_sha256="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            recorded_at_utc="2026-12-26T07:01:00Z", impacted_line_indices=[0], estimated_exposure_cents=None,
            vob_prompt_key="outpatient_facility_coinsurance_cap",
        )
        b_res = ul.make_blocker(
            run_id="run-1", claim_token="tok_8d12f0a93c442e19", rating_area="RA3",
            artifact_type="SBC", term_domain="COPAY", statute_context=[],
            blocking_severity="SOFT_BLOCK", resolution_status="VERIFIED_BY_VOB", fallback_policy_used="NONE_NO_ZERO_DEFAULT",
            manifest_sha256="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            recorded_at_utc="2026-12-26T07:01:00Z", impacted_line_indices=[1], estimated_exposure_cents=None,
            vob_prompt_key="copay_vs_coinsurance_pos_trigger",
        )
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            src = td / "ledger.jsonl"
            src.write_text(json.dumps(b_open, sort_keys=True) + "\n" + json.dumps(b_res, sort_keys=True) + "\n")
            open_out = td / "open.jsonl"
            resolved_out = td / "resolved.jsonl"
            r = subprocess.run([sys.executable, str(SCRIPT), "--ledger", str(src), "--open-out", str(open_out), "--resolved-out", str(resolved_out), "--json"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            data = json.loads(r.stdout)
            self.assertEqual(data["open"], 1)
            self.assertEqual(data["resolved"], 1)
            self.assertEqual(len(open_out.read_text().strip().splitlines()), 1)

    def test_refuses_symlink_source(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            real = td / "real.jsonl"; real.write_text("")
            link = td / "link.jsonl"
            try:
                link.symlink_to(real)
            except OSError:
                self.skipTest("symlinks not supported")
            r = subprocess.run([sys.executable, str(SCRIPT), "--ledger", str(link), "--open-out", str(td/"o.jsonl"), "--resolved-out", str(td/"r.jsonl")], capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
