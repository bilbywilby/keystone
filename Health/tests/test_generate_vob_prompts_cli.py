import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "generate_vob_prompts.py"
SRC = ROOT / "Health" / "src"


def load_unknowns():
    import importlib.util
    spec = importlib.util.spec_from_file_location("unknowns_ledger", SRC / "unknowns_ledger.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestGenerateVoBPromptsCLI(unittest.TestCase):
    def _ledger(self, td: Path) -> Path:
        m = load_unknowns()
        b = m.make_blocker(
            run_id="run-1", claim_token="tok_4a91c8e20b771f33", rating_area="RA3",
            artifact_type="EOC", term_domain="COINSURANCE", statute_context=["PA_SB_1071"],
            blocking_severity="HARD_BLOCK", resolution_status="OPEN", fallback_policy_used="NONE_NO_ZERO_DEFAULT",
            manifest_sha256="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            recorded_at_utc="2026-12-26T07:01:00Z", impacted_line_indices=[0], estimated_exposure_cents=None,
            vob_prompt_key="outpatient_facility_coinsurance_cap",
        )
        p = td / "unknowns.jsonl"
        p.write_text(json.dumps(b, sort_keys=True) + "\n", encoding="utf-8")
        return p

    def test_json_output(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            lp = self._ledger(td)
            out = td / "out.json"
            r = subprocess.run([sys.executable, str(SCRIPT), "--ledger", str(lp), "--format", "json", "--out", str(out)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            data = json.loads(out.read_text())
            self.assertEqual(data["status"], "BLOCKED")
            self.assertEqual(data["count"], 1)
            self.assertEqual(data["sheets"][0]["vob_prompt_key"], "outpatient_facility_coinsurance_cap")

    def test_md_output(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            lp = self._ledger(td)
            r = subprocess.run([sys.executable, str(SCRIPT), "--ledger", str(lp), "--format", "md"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("VoB Prompt Sheets", r.stdout)
            self.assertIn("UNSPECIFIED", r.stdout)
            self.assertNotIn("$0.00 + UNSPECIFIED", r.stdout)

    def test_missing_file_is_error(self):
        r = subprocess.run([sys.executable, str(SCRIPT), "--ledger", "/nope/missing.jsonl"], capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
