import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "rate_benchmark_overlay.py"


class RateBenchmarkOverlayTests(unittest.TestCase):
    def test_joins_multiplier_by_rating_area(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            inp = td / "claims.json"
            inp.write_text(json.dumps([
                {"rating_area": "RA1", "billed_amount": 100, "allowed_amount": 80},
                {"rating_area": "RA9", "billed_amount": 100, "allowed_amount": 80},
            ]), encoding="utf-8")
            bench = td / "bench.csv"
            bench.write_text("rating_area,multiplier\nRA1,1.05\nRA2,0.98\n", encoding="utf-8")
            out = td / "out.json"
            r = subprocess.run([sys.executable, str(SCRIPT), "--input", str(inp), "--benchmarks", str(bench), "--out", str(out)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            report = json.loads(out.read_text())
            self.assertEqual(report["matched_rows"], 1)
            self.assertEqual(report["rows"][0]["benchmark_multiplier"], 1.05)
            self.assertEqual(report["rows"][0]["benchmark_allowed_estimate"], 84.0)
            self.assertIsNone(report["rows"][1]["benchmark_multiplier"])


if __name__ == "__main__":
    unittest.main()
