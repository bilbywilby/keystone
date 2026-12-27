import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "bundle_reviewer_packet.py"


class TestBundleReviewerPacketGates(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

        self.refs = self.tmp / "REFERENCES.csv"
        self.refs.write_text("ref_id,title,canonical_url_or_doc,version_date_or_access_date,owner,notes\nREF-EOB,EOB,,,test,test\n", encoding="utf-8")

        self.good_letter = self.tmp / "appeal_good.md"
        self.good_letter.write_text(
            "Hello,\n\nThe claim was denied on 2025-01-15. [REF:REF-EOB]\n\nThank you,\n",
            encoding="utf-8",
        )

        self.bad_letter = self.tmp / "appeal_bad.md"
        self.bad_letter.write_text(
            "Hello,\n\nThe claim was denied on 2025-01-15. [REF:REF-UNKNOWN-999]\n\nThank you,\n",
            encoding="utf-8",
        )

        self.pii_json = self.tmp / "claim_pii.json"
        self.pii_json.write_text(
            json.dumps({"claim_id": "C1", "meta": {"contact": {"email": "pat@example.com"}}}),
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _run(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, check=False)

    def test_letter_without_references_fails_closed(self) -> None:
        out_dir = self.tmp / "pkt_no_refs"
        proc = self._run("--out-dir", str(out_dir), str(self.good_letter))
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("REFERENCES_REQUIRED_FOR_LETTERS", proc.stderr)
        self.assertFalse(out_dir.exists())

    def test_bad_citation_fails_closed_no_output_dir(self) -> None:
        out_dir = self.tmp / "pkt_bad_cite"
        proc = self._run("--out-dir", str(out_dir), "--references", str(self.refs), str(self.bad_letter))
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("LETTER_LINT_FAILED", proc.stderr)
        self.assertFalse(out_dir.exists())

    def test_nested_pii_fails_closed_by_default(self) -> None:
        out_dir = self.tmp / "pkt_pii_block"
        proc = self._run("--out-dir", str(out_dir), "--references", str(self.refs), str(self.good_letter), str(self.pii_json))
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("PII_DETECTED_FAIL_CLOSED", proc.stderr)
        self.assertFalse(out_dir.exists())

    def test_valid_packet_with_redacted_json_and_verified_manifest(self) -> None:
        out_dir = self.tmp / "pkt_ok"
        proc = self._run(
            "--out-dir", str(out_dir),
            "--references", str(self.refs),
            "--write-redacted-json",
            str(self.good_letter), str(self.pii_json),
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
        self.assertTrue(out_dir.is_dir())

        written_json = (out_dir / "claim_pii.json").read_text(encoding="utf-8")
        self.assertNotIn("pat@example.com", written_json)
        self.assertTrue((out_dir / "REDACTION_AUDIT.json").is_file())
        audit = json.loads((out_dir / "REDACTION_AUDIT.json").read_text(encoding="utf-8"))
        self.assertIn("claim_pii.json", audit)

        manifest = (out_dir / "MANIFEST.sha256").read_text(encoding="utf-8").strip().splitlines()
        self.assertGreaterEqual(len(manifest), 3)
        for line in manifest:
            expected_hash, name = line.split("  ", 1)
            actual_hash = hashlib.sha256((out_dir / name).read_bytes()).hexdigest()
            self.assertEqual(actual_hash, expected_hash, msg=f"mismatch for {name}")


if __name__ == "__main__":
    unittest.main()
