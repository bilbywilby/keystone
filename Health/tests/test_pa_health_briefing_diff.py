#!/usr/bin/env python3
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "pa_health_briefing_diff.py"


def _snap(sid, **params):
    return {
        "schema_version": "1.0.0",
        "snapshot_id": sid,
        "program": "MEDICAID_MA",
        "rule_layer": "MUTABLE_THRESHOLD",
        "title": "t",
        "jurisdiction": "JOINT_FED_PA",
        "effective_date": "2027-01-01",
        "status": "ACTIVE",
        "verified_date": "2026-12-26",
        "authority_citation": "P.L. 119-21",
        "source_urls": [{"url": "https://www.pa.gov/agencies/dhs/resources/medicaid/medicaid-changes", "source_type": "STATE_AGENCY", "publisher": "PA DHS", "retrieved_at": "2026-12-26"}],
        "parameters": params,
    }


class TestPaHealthBriefingDiff(unittest.TestCase):
    def test_no_substantive_changes(self):
        with tempfile.TemporaryDirectory() as td:
            a = Path(td) / "a.json"
            b = Path(td) / "b.json"
            a.write_text(json.dumps([_snap("ma-2027-retroactive-window", retroactive_months_expansion=1, retroactive_months_other=2)]))
            b.write_text(json.dumps([_snap("ma-2027-retroactive-window", retroactive_months_expansion=1, retroactive_months_other=2)]))
            p = subprocess.run([sys.executable, str(SCRIPT), str(a), str(b)], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0)
            self.assertIn("No substantive rule or threshold changes detected.", p.stdout)

    def test_detects_modified_threshold_and_exit_code(self):
        with tempfile.TemporaryDirectory() as td:
            a = Path(td) / "a.json"
            b = Path(td) / "b.json"
            a.write_text(json.dumps([_snap("ma-2027-retroactive-window", retroactive_months_expansion=1, retroactive_months_other=2)]))
            b.write_text(json.dumps([_snap("ma-2027-retroactive-window", retroactive_months_expansion=3, retroactive_months_other=2)]))
            p = subprocess.run([sys.executable, str(SCRIPT), str(a), str(b), "--exit-code"], capture_output=True, text=True)
            self.assertEqual(p.returncode, 2)
            self.assertIn("parameters.retroactive_months_expansion", p.stdout)
            self.assertIn("`1` -> `3`", p.stdout)

    def test_refuses_symlink(self):
        with tempfile.TemporaryDirectory() as td:
            real = Path(td) / "real.json"
            link = Path(td) / "link.json"
            real.write_text(json.dumps([_snap("ma-2027-retroactive-window")]))
            os.symlink(real, link)
            p = subprocess.run([sys.executable, str(SCRIPT), str(link), str(real)], capture_output=True, text=True)
            self.assertNotEqual(p.returncode, 0)
            self.assertIn("Refusing symlinked path", p.stderr + p.stdout)


    def test_golden_2026_2027_rollover_fixture(self):
        old = ROOT / "briefings" / "pa-health-public" / "fixtures" / "pa_snapshot_2026-12-25.golden.json"
        new = ROOT / "briefings" / "pa-health-public" / "fixtures" / "pa_snapshot_2026-12-26.golden.json"
        p = subprocess.run([sys.executable, str(SCRIPT), str(old), str(new)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        expected = (
            f"### PA Health Snapshot Changelog (`{old}` -> `{new}`)\n\n"
            "- **Added:** 0 | **Modified:** 1 | **Removed:** 0\n\n"
            "#### Modified\n"
            "- `ma-2027-retroactive-window` (MEDICAID_MA)\n"
            "  - `parameters.retroactive_months_expansion`: `3` -> `1`\n"
            "  - `parameters.retroactive_months_other`: `3` -> `2`\n"
        )
        self.assertEqual(p.stdout, expected)

    def test_golden_hold_harmless_to_active_transition(self):
        old = ROOT / "briefings" / "pa-health-public" / "fixtures" / "pa_snapshot_2026-12-18_hold_harmless.golden.json"
        new = ROOT / "briefings" / "pa-health-public" / "fixtures" / "pa_snapshot_2027-07-01_active.golden.json"
        p = subprocess.run([sys.executable, str(SCRIPT), str(old), str(new)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        expected = (
            f"### PA Health Snapshot Changelog (`{old}` -> `{new}`)\n\n"
            "- **Added:** 0 | **Modified:** 1 | **Removed:** 0\n\n"
            "#### Modified\n"
            "- `ma-2027-work-req-hold-harmless` (MEDICAID_MA)\n"
            "  - `status`: `HOLD_HARMLESS` -> `ACTIVE`\n"
        )
        self.assertEqual(p.stdout, expected)

if __name__ == "__main__":
    unittest.main(verbosity=2)
