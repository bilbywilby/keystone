import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "variance_heatmap.py"


class VarianceHeatmapTests(unittest.TestCase):
    def test_aggregates_variance(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            inp = td / "rows.json"
            inp.write_text(json.dumps([
                {"rating_area": "RA1", "payer_bucket": "commercial", "code": "99213", "billed_amount": 200, "allowed_amount": 120, "paid_amount": 100},
                {"rating_area": "RA1", "payer_bucket": "commercial", "code": "99213", "billed_amount": 100, "allowed_amount": 80, "paid_amount": 60},
            ]), encoding="utf-8")
            out = td / "heat.json"
            r = subprocess.run([sys.executable, str(SCRIPT), "--input", str(inp), "--out", str(out)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            report = json.loads(out.read_text())
            self.assertEqual(report["groups"], 1)
            cell = report["cells"][0]
            self.assertEqual(cell["count"], 2)
            self.assertEqual(cell["billed_sum"], 300.0)
            self.assertEqual(cell["allowed_sum"], 200.0)
            self.assertEqual(cell["paid_sum"], 160.0)
            self.assertEqual(cell["variance_billed_minus_allowed"], 100.0)


if __name__ == "__main__":
    unittest.main()
