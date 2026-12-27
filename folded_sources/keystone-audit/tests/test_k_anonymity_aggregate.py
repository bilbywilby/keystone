import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "k_anonymity_aggregate.py"


class KAnonymityAggregateTests(unittest.TestCase):
    def test_suppresses_small_cells_and_drops_identifiers(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            inp = td / "rows.json"
            rows = []
            # 11 rows in a large group
            for i in range(11):
                rows.append({
                    "record_id": f"R{i}", "patient_name": "Jane Doe", "ssn": "123-45-6789",
                    "rating_area": "RA1", "payer_bucket": "commercial", "carc_code": "CO-45",
                    "variance_band": "high", "denied": i % 2 == 0, "billed_amount": 100.0, "allowed_amount": 80.0,
                })
            # 2 rows in a small group (must be suppressed at k=11)
            for i in range(2):
                rows.append({
                    "member_id": f"M{i}", "email": "x@example.test",
                    "rating_area": "RA9", "payer_bucket": "medicaid", "carc_code": "CO-16",
                    "variance_band": "low", "denied": True, "billed_amount": 50.0,
                })
            inp.write_text(json.dumps(rows), encoding="utf-8")
            out = td / "agg.json"
            r = subprocess.run([sys.executable, str(SCRIPT), "--input", str(inp), "--out", str(out), "--k", "11"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            report = json.loads(out.read_text())
            self.assertEqual(report["k"], 11)
            self.assertEqual(report["suppressed_groups"], 1)
            # no identifiers in output
            text = out.read_text()
            for bad in ["Jane Doe", "123-45-6789", "x@example.test", "record_id", "ssn", "member_id", "email"]:
                self.assertNotIn(bad, text)
            # small cell suppressed
            small = [c for c in report["cells"] if c["rating_area"] == "RA9"][0]
            self.assertTrue(small["suppressed"])
            self.assertEqual(small["count"], "<k")
            # large cell present
            big = [c for c in report["cells"] if c["rating_area"] == "RA1"][0]
            self.assertFalse(big["suppressed"])
            self.assertEqual(big["count"], 11)

    def test_rejects_k_below_5(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            inp = td / "rows.json"
            inp.write_text("[]", encoding="utf-8")
            out = td / "agg.json"
            r = subprocess.run([sys.executable, str(SCRIPT), "--input", str(inp), "--out", str(out), "--k", "4"], capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
