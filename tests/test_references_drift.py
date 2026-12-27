import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "check_references_drift.py"


class ReferencesDriftTests(unittest.TestCase):
    def test_repo_references_have_no_unknown_citations(self) -> None:
        r = subprocess.run([sys.executable, str(SCRIPT), "--references", str(ROOT / "Health/resources/REFERENCES.csv"), "--scan", str(ROOT / "Health/resources")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(json.loads(r.stdout)["ok"])

    def test_unknown_ref_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            refs = td / "refs.csv"
            refs.write_text("ref_id,title,canonical_url_or_doc,version_date_or_access_date,owner,notes\nREF-EOB,EOB,,,t,t\n", encoding="utf-8")
            doc = td / "doc.md"
            doc.write_text("see [REF:REF-NOPE]\n", encoding="utf-8")
            r = subprocess.run([sys.executable, str(SCRIPT), "--references", str(refs), "--scan", str(doc)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            obj = json.loads(r.stdout)
            self.assertFalse(obj["ok"])


if __name__ == "__main__":
    unittest.main()
