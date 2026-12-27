import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "denial_pattern_radar.py"


class DenialPatternRadarTests(unittest.TestCase):
    def test_aggregates_carc_rarc(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            inp = td / "rows.json"
            inp.write_text(json.dumps([
                {"carc_code": "CO-45", "rarc_code": "N54", "denied": True, "billed_amount": 100},
                {"carc_code": "CO-45", "rarc_code": "N54", "denied": False, "billed_amount": 50},
                {"carc_code": "CO-16", "rarc_code": "M76", "denied": True, "billed_amount": 25},
            ]), encoding="utf-8")
            out = td / "radar.json"
            r = subprocess.run([sys.executable, str(SCRIPT), "--input", str(inp), "--out", str(out)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            report = json.loads(out.read_text())
            self.assertEqual(report["input_rows"], 3)
            self.assertEqual(report["denied_rows"], 2)
            self.assertEqual(report["top_carc"][0]["code"], "CO-45")
            self.assertEqual(report["top_carc"][0]["count"], 2)
            self.assertEqual(report["top_carc"][0]["denied_count"], 1)


if __name__ == "__main__":
    unittest.main()
