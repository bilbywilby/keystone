import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "bundle_reviewer_packet.py"


class BundleReviewerPacketDeadlineTests(unittest.TestCase):
    def test_bundle_includes_deadlines_ics_and_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            refs = td / "REFERENCES.csv"
            refs.write_text("ref_id,title,canonical_url_or_doc,version_date_or_access_date,owner,notes\nREF-EOB,EOB,,,test,test\n", encoding="utf-8")
            letter = td / "appeal.md"
            letter.write_text("Hello,\n\nThe claim was denied on 2025-01-15. [REF:REF-EOB]\n\nThank you,\n", encoding="utf-8")
            deadline = td / "deadline.json"
            deadline.write_text(json.dumps({"program":"MEDICAID_MA","event":"eligibility_appeal","notice_date":"2027-01-10","due_date":"2027-02-09","summary":"PA MA eligibility appeal deadline","legal_basis":"42 CFR 431.221(d); 55 Pa. Code 275.3(b)(1)"}), encoding="utf-8")
            out = td / "packet"
            r = subprocess.run([
                sys.executable, str(SCRIPT),
                "--out-dir", str(out),
                "--references", str(refs),
                "--deadline-json", str(deadline),
                str(letter),
            ], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            ics = (out / "deadlines.ics").read_text(encoding="utf-8")
            self.assertIn("BEGIN:VCALENDAR", ics)
            self.assertIn("20270209", ics)
            manifest = (out / "MANIFEST.sha256").read_text(encoding="utf-8")
            self.assertIn("deadlines.ics", manifest)
            self.assertIn("appeal.md", manifest)
            # verify manifest
            for line in manifest.strip().splitlines():
                expected, name = line.split("  ", 1)
                actual = hashlib.sha256((out / name).read_bytes()).hexdigest()
                self.assertEqual(actual, expected, name)


if __name__ == "__main__":
    unittest.main()
