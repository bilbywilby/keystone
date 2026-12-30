import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "direct_pay_autopilot.py"


class DirectPayAutopilotSmokeTests(unittest.TestCase):
    def test_dict_shaped_benchmark_and_crosswalk(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            bill = td / "bill.json"
            bill.write_text(json.dumps({
                "provider": "Example",
                "lines": [{"charge_code": "REV450", "billed_cents": 20000}],
            }), encoding="utf-8")
            bench = td / "bench.json"
            bench.write_text(json.dumps({"rows": [{"code": "99213", "median_cents": 10000}]}), encoding="utf-8")
            crosswalk = td / "cw.json"
            crosswalk.write_text(json.dumps([{"source_code": "REV450", "cpt": "99213"}]), encoding="utf-8")
            out = td / "out"
            p = subprocess.run([sys.executable, str(SCRIPT), "--bill-json", str(bill), "--benchmark-json", str(bench), "--crosswalk-json", str(crosswalk), "--case-id", "C1", "--billed-cents", "20000", "--out-dir", str(out)], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            packet = json.loads((out / "dispute_packet.json").read_text(encoding="utf-8"))
            self.assertIn("benchmark_gate", packet)
            self.assertIn("coding_checks", packet)
            self.assertIn("statute_route", packet)
            self.assertEqual(packet["benchmark_gate"]["gate_status"], "DISPUTE_OVER_BENCHMARK")
            self.assertEqual(packet["charge_code_crosswalk"]["unmapped_count"], 0)
            self.assertTrue(packet["packet_sha256"])


if __name__ == "__main__":
    unittest.main()
