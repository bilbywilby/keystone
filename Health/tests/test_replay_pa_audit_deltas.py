import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "replay_pa_audit_deltas.py"


def load_mod():
    name = "replay_pa_audit_deltas"
    spec = importlib.util.spec_from_file_location(name, SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError(name)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


class ReplayPaAuditDeltasTests(unittest.TestCase):
    def _sample_pair(self):
        r = load_mod()
        fixture = {
            "claim_id": "CLM-RA3-001",
            "rating_area": "RA3",
            "conversion_factor_cents": 3235,
            "rvu_total": "2.5000",
            "gpci_multiplier_override": "0.9900",
            "is_facility": False,
            "billed_cents": 12000,
            "ncci_pairs": [{"code": "99213-25", "indicator": "1", "active": True}],
        }
        actual = r.default_pa_audit_evaluator(fixture)
        expected = {
            "claim_id": "CLM-RA3-001",
            "expected_gpci_multiplier": actual["gpci_multiplier"],
            "expected_fmv_cents": actual["fmv_cents"],
            "expected_ncci_blocked": actual["ncci_blocked"],
            "expected_ncci_indicator": actual["ncci_indicator"],
            "expected_risk_flag": actual["risk_flag"],
        }
        return r, fixture, expected

    def test_exact_match_passes(self):
        r, fixture, expected = self._sample_pair()
        self.assertEqual(r.compare_fixture_deltas([fixture], [expected]), [])

    def test_detects_fmv_cent_drift(self):
        r, fixture, expected = self._sample_pair()
        expected["expected_fmv_cents"] += 1
        mismatches = r.compare_fixture_deltas([fixture], [expected])
        self.assertEqual(len(mismatches), 1)
        self.assertEqual(mismatches[0].field, "fmv_cents")

    def test_detects_ncci_indicator_0_block_mismatch(self):
        r, fixture, expected = self._sample_pair()
        fixture["ncci_pairs"] = [{"code": "00000-00", "indicator": "0", "active": True}]
        mismatches = r.compare_fixture_deltas([fixture], [expected])
        self.assertTrue(any(m.field == "ncci_blocked" for m in mismatches))

    def test_rejects_binary_float_in_expected_gpci(self):
        r, fixture, expected = self._sample_pair()
        expected["expected_gpci_multiplier"] = 0.99
        with self.assertRaises(ValueError):
            r.compare_fixture_deltas([fixture], [expected])

    def test_cli_exit_codes(self):
        r, fixture, expected = self._sample_pair()
        with tempfile.TemporaryDirectory() as td:
            fx = Path(td) / "fixtures.jsonl"
            ex = Path(td) / "expected.jsonl"
            fx.write_text(json.dumps(fixture) + "\n", encoding="utf-8")
            ex.write_text(json.dumps(expected) + "\n", encoding="utf-8")
            proc = subprocess.run([sys.executable, str(SCRIPT), str(fx), str(ex)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            expected["expected_fmv_cents"] += 5
            ex.write_text(json.dumps(expected) + "\n", encoding="utf-8")
            proc2 = subprocess.run([sys.executable, str(SCRIPT), str(fx), str(ex)], capture_output=True, text=True)
            self.assertEqual(proc2.returncode, 1, proc2.stdout + proc2.stderr)


if __name__ == "__main__":
    unittest.main()
