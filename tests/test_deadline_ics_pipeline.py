import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class DeadlineIcsPipelineTests(unittest.TestCase):
    def test_pa_deadline_json_feeds_ics_export(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            deadline_json = td / "deadline.json"
            ics_out = td / "deadline.ics"

            r1 = subprocess.run(
                [sys.executable, str(ROOT / "scripts/pa_appeal_deadlines.py"),
                 "--program", "MEDICAID_MA", "--event", "eligibility_appeal",
                 "--notice-date", "2027-01-10"],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(r1.returncode, 0, r1.stdout + r1.stderr)
            obj = json.loads(r1.stdout)
            self.assertEqual(obj["due_date"], "2027-02-09")
            deadline_json.write_text(r1.stdout, encoding="utf-8")

            r2 = subprocess.run(
                [sys.executable, str(ROOT / "scripts/deadline_radar_ics.py"),
                 "--input", str(deadline_json), "--out", str(ics_out)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
            out = json.loads(r2.stdout)
            self.assertTrue(out["ok"])
            self.assertEqual(out["events"], 1)

            ics = ics_out.read_text(encoding="utf-8")
            self.assertIn("BEGIN:VCALENDAR", ics)
            self.assertIn("BEGIN:VEVENT", ics)
            self.assertIn("DTSTART;VALUE=DATE:20270209", ics)
            self.assertIn("END:VEVENT", ics)


if __name__ == "__main__":
    unittest.main()
