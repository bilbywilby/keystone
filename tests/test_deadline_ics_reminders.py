import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class DeadlineIcsRemindersTests(unittest.TestCase):
    def test_valarm_and_mail_reminder_present(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            inp = td / "d.json"
            inp.write_text(json.dumps({"summary": "Appeal due", "due_date": "2027-02-09", "description": "Base note"}), encoding="utf-8")
            out = td / "d.ics"
            r = subprocess.run([sys.executable, str(ROOT / "scripts/deadline_radar_ics.py"), "--input", str(inp), "--out", str(out), "--reminder-days", "7,3,1", "--mail-days", "5"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            ics = out.read_text(encoding="utf-8")
            self.assertIn("BEGIN:VALARM", ics)
            self.assertIn("TRIGGER:-P7D", ics)
            self.assertIn("TRIGGER:-P5D", ics)
            self.assertIn("Mail-by reminder", ics)


    def test_fixed_dtstamp_is_deterministic(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            inp = td / "d.json"
            inp.write_text(json.dumps({"summary": "Appeal due", "due_date": "2027-02-09"}), encoding="utf-8")
            out = td / "d.ics"
            r = subprocess.run([sys.executable, str(ROOT / "scripts/deadline_radar_ics.py"), "--input", str(inp), "--out", str(out), "--dtstamp", "20260101T000000Z", "--reminder-days", ""], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            ics = out.read_text(encoding="utf-8")
            self.assertIn("DTSTAMP:20260101T000000Z", ics)
            self.assertNotIn("BEGIN:VALARM", ics)


if __name__ == "__main__":
    unittest.main()
