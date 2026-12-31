import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WRAPPER = ROOT / "scripts" / "run_direct_pay_autopilot.py"


class DirectPayAutopilotWrapperSmokeTests(unittest.TestCase):
    def test_wrapper_promotes_and_verifies_manifest(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            bill = td / "bill.json"
            bill.write_text(json.dumps({
                "lines": [{"code": "99213", "billed_cents": 20000}]
            }), encoding="utf-8")
            out = td / "out"
            p = subprocess.run([sys.executable, str(WRAPPER), "--bill-json", str(bill), "--case-id", "C1", "--billed-cents", "20000", "--out-dir", str(out)], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            self.assertTrue((out / "dispute_packet.json").is_file())
            self.assertTrue((out / "settlement_letter_en.txt").is_file())
            self.assertTrue((out / "settlement_letter_es.txt").is_file())
            self.assertTrue((out / "summary.json").is_file())
            self.assertTrue((out / "MANIFEST.sha256").is_file())
            receipt = json.loads((out / "audit_receipt.json").read_text(encoding="utf-8"))
            self.assertTrue(receipt["manifest_verified"])
            self.assertEqual(len(receipt["manifest_sha256"]), 64)
            self.assertEqual(receipt["packet_sha256"], json.loads((out / "summary.json").read_text(encoding="utf-8"))["packet_sha256"])
            ledger = (out / "audit_receipts.jsonl").read_text(encoding="utf-8").strip().splitlines()
            self.assertEqual(len(ledger), 1)
            self.assertEqual(json.loads(ledger[0])["case_id"], "C1")
            # manifest should verify (script already does), but confirm format
            manifest = (out / "MANIFEST.sha256").read_text(encoding="utf-8").strip().splitlines()
            self.assertTrue(any(line.endswith("  dispute_packet.json") for line in manifest))
            self.assertTrue(any(line.endswith("  settlement_letter_en.txt") for line in manifest))


if __name__ == "__main__":
    unittest.main()
