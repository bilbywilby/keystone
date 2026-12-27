import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class RenderFrontendGateReportTests(unittest.TestCase):
    def test_renders_sarif_and_markdown(self) -> None:
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as td:
            td = Path(td)
            sarif = td / "gate.sarif"
            md = td / "gate.md"
            r = subprocess.run(
                [sys.executable, str(ROOT / "scripts/render_frontend_gate_report.py"),
                 "--gate", str(ROOT / "docs/frontend_checklist_gate.json"),
                 "--sarif-out", str(sarif), "--md-out", str(md)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            obj = json.loads(r.stdout)
            self.assertTrue(obj["ok"])
            sarif_obj = json.loads(sarif.read_text())
            self.assertEqual(sarif_obj["version"], "2.1.0")
            self.assertIn("runs", sarif_obj)
            md_text = md.read_text()
            self.assertIn("frontend-checklist-gate-report", md_text)
            self.assertIn("PASS", md_text)


if __name__ == "__main__":
    unittest.main()
