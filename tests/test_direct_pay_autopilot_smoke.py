import hashlib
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
    def test_packet_contains_complete_real_world_review_blocks(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            bill = td / "bill.json"
            bill.write_text(json.dumps({
                "provider": "Example Hospital",
                "bill_date": "2026-06-01",
                "lines": [{"code": "99285", "billed_cents": 13000, "date_of_service": "2026-06-01", "npi": "1234567890", "units": 1}],
                "fap_profile": {"annual_income_cents": 3000000, "household_size": 2},
                "timeline_events": [{"ts": "2026-06-02", "event": "bill_received", "note": "Initial statement"}],
            }), encoding="utf-8")
            out = td / "out"
            p = subprocess.run([sys.executable, str(SCRIPT), "--bill-json", str(bill), "--out-dir", str(out), "--case-id", "C-REAL"], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            packet = json.loads((out / "dispute_packet.json").read_text(encoding="utf-8"))
            self.assertIn("bill_intake", packet)
            self.assertIn("duplicate_line_review", packet)
            self.assertIn("charity_coverage_route", packet)
            self.assertIn("dispute_timeline", packet)
            self.assertIn("input_provenance", packet)
            self.assertEqual(packet["dispute_timeline"]["entry_count"], 1)

    def test_duplicate_json_keys_fail_closed(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            bill = td / "bill.json"
            bill.write_text('{"lines":[],"lines":[{"code":"99213","billed_cents":100}]}', encoding="utf-8")
            out = td / "out"
            p = subprocess.run([sys.executable, str(SCRIPT), "--bill-json", str(bill), "--out-dir", str(out)], cwd=ROOT, capture_output=True, text=True)
            self.assertNotEqual(p.returncode, 0)
            self.assertIn("duplicate JSON key", p.stderr)

    def test_scanned_source_requires_ocr_metadata(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            bill = td / "bill.json"
            bill.write_text(json.dumps({
                "provider": "Example",
                "bill_date": "2026-06-01",
                "source_document": {"kind": "scanned", "ocr": {"confidence": 0.8, "engine": "tesseract", "engine_version": "5", "manual_review_required": False}},
                "lines": [{"code": "99213", "billed_cents": 1000, "date_of_service": "2026-06-01"}],
            }), encoding="utf-8")
            p = subprocess.run([sys.executable, str(SCRIPT), "--bill-json", str(bill), "--out-dir", str(td / "out")], cwd=ROOT, capture_output=True, text=True)
            self.assertNotEqual(p.returncode, 0)
            self.assertIn("manual_review_required", p.stderr)

    def test_duplicate_line_fingerprints_are_reported(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            bill = td / "bill.json"
            bill.write_text(json.dumps({
                "provider": "Example",
                "bill_date": "2026-06-01",
                "lines": [
                    {"code": "99213", "billed_cents": 1000, "date_of_service": "2026-06-01", "units": 1},
                    {"code": "99213", "billed_cents": 1000, "date_of_service": "2026-06-01", "units": 1},
                ],
            }), encoding="utf-8")
            out = td / "out"
            p = subprocess.run([sys.executable, str(SCRIPT), "--bill-json", str(bill), "--out-dir", str(out)], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            packet = json.loads((out / "dispute_packet.json").read_text(encoding="utf-8"))
            self.assertGreaterEqual(packet["claim_fingerprints"]["duplicate_fingerprint_count"], 1)
            self.assertTrue(any("duplicate line fingerprints" in s.lower() for s in packet.get("next_steps", [])))

    def test_manual_review_flag_unifies_source_and_ocr_signals(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            bill = td / "bill.json"
            bill.write_text(json.dumps({
                "provider": "Example Hospital",
                "bill_date": "2026-06-01",
                "source_document": {"kind": "scanned", "ocr": {"confidence": 0.99, "engine": "tesseract", "engine_version": "5", "manual_review_required": True}},
                "lines": [{"code": "99285", "billed_cents": 13000, "date_of_service": "2026-06-01", "npi": "1234567890", "units": 1}],
            }), encoding="utf-8")
            out = td / "out"
            p = subprocess.run([sys.executable, str(SCRIPT), "--bill-json", str(bill), "--out-dir", str(out)], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            packet = json.loads((out / "dispute_packet.json").read_text(encoding="utf-8"))
            summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
            self.assertTrue(packet["manual_review_required"])
            self.assertTrue(summary["manual_review_required"])

    def test_packet_sha256_covers_final_payload(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            bill = td / "bill.json"
            bill.write_text(json.dumps({
                "provider": "Example Hospital",
                "bill_date": "2026-06-01",
                "lines": [{"code": "99285", "billed_cents": 13000, "date_of_service": "2026-06-01", "npi": "1234567890", "units": 1}],
                "fap_profile": {"is_nonprofit": True, "extra_unknown": "keep-me-visible"},
                "timeline_events": [{"ts": "2026-06-02", "event": "bill_received", "note": "Initial statement"}],
            }), encoding="utf-8")
            out = td / "out"
            p = subprocess.run([sys.executable, str(SCRIPT), "--bill-json", str(bill), "--out-dir", str(out), "--case-id", "C-SHA"], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            packet = json.loads((out / "dispute_packet.json").read_text(encoding="utf-8"))
            expected = hashlib.sha256(json.dumps({k: v for k, v in packet.items() if k != "packet_sha256"}, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()
            self.assertEqual(packet["packet_sha256"], expected)
            self.assertIn("extra_unknown", packet["charity_coverage_route"]["unsupported_profile_fields"])
            self.assertEqual(packet["dispute_timeline"]["entry_count"], 1)

    def test_symlinked_bill_input_is_refused(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            real = td / "real.json"
            real.write_text(json.dumps({"lines": [{"code":"99213", "billed_cents":1000}]}), encoding="utf-8")
            link = td / "bill.json"
            try:
                os.symlink(real, link)
            except (OSError, NotImplementedError):
                self.skipTest("symlink unavailable")
            p = subprocess.run([sys.executable, str(SCRIPT), "--bill-json", str(link), "--out-dir", str(td / "out")], cwd=ROOT, capture_output=True, text=True)
            self.assertNotEqual(p.returncode, 0)
            self.assertIn("symlink", p.stderr)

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
