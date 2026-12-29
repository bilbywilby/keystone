import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class KeystoneDisputeCliTests(unittest.TestCase):
    def test_ingest_compile_verify_summary(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            bill = td / "bill.json"
            bill.write_text(json.dumps({
                "case_id": "case1",
                "subject_id": "patient-123",
                "lines": [{
                    "line_id": "ln_001", "code_system": "CPT", "code": "70553", "modifiers": ["26"],
                    "units": 1, "billed_cents": 245000, "anchor_source": "PA_RA4_GPCI_MPFS_X250",
                    "anchor_cents": 98000, "anchor_effective_date": "2026-01-01", "anchor_stale_days": 362
                }]
            }), encoding="utf-8")
            salt = td / "salt.bin"
            salt.write_bytes(b"0123456789abcdef0123456789abcdef")
            ledger = td / "dispute_ledger.jsonl"
            env = dict(os.environ)
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            r = subprocess.run([sys.executable, "-m", "keystone_dispute", "ingest", "--bill", str(bill), "--salt-file", str(salt), "--threshold", "0.10", "--out", str(ledger)], cwd=str(ROOT), env=env, text=True, capture_output=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            out = json.loads(r.stdout)
            self.assertTrue(out["ok"])
            r = subprocess.run([sys.executable, "-m", "keystone_dispute", "compile", "--ledger", str(ledger), "--case-id", "case1", "--packet-id", "pkt_001", "--statutes", "pa,nsa", "--out-dir", str(td/"pkt")], cwd=str(ROOT), env=env, text=True, capture_output=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = subprocess.run([sys.executable, "-m", "keystone_dispute", "verify", "--ledger", str(ledger), "--manifest", str(td/"pkt"/"MANIFEST.sha256")], cwd=str(ROOT), env=env, text=True, capture_output=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            v = json.loads(r.stdout)
            self.assertTrue(v["ok"])
            self.assertEqual(v["event_count"], 2)
            # bundle artifacts
            for name in ["packet_meta.json","benchmark_deltas.jsonl","citations.json","disclosure_report.json","packet.json","packet.md","MANIFEST.sha256"]:
                self.assertTrue((td/"pkt"/name).exists(), name)
            # tamper
            lines = ledger.read_text(encoding="utf-8").splitlines()
            obj = json.loads(lines[0]); obj["billed_cents"] = 1; lines[0] = json.dumps(obj)
            tampered = td / "tampered.jsonl"
            tampered.write_text("\n".join(lines) + "\n", encoding="utf-8")
            r = subprocess.run([sys.executable, "-m", "keystone_dispute", "verify", "--ledger", str(tampered)], cwd=str(ROOT), env=env, text=True, capture_output=True)
            self.assertEqual(r.returncode, 2)
            self.assertFalse(json.loads(r.stdout)["ok"])


if __name__ == "__main__":
    unittest.main()
