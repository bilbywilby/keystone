"""Golden/contract tests for plain-English summary and report outputs."""

from __future__ import annotations

import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "Health" / "fixtures"


class TestPlainReportGolden(unittest.TestCase):
    def test_plain_english_summary_nsa_fixture(self) -> None:
        proc = subprocess.run(
            [sys.executable, "Health/src/plain_english_summary.py", "Health/fixtures/claim_fixtures_nsa_oon.json"],
            cwd=str(ROOT), capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = proc.stdout
        for token in [
            "Claim: EXP-2023-001-NSA",
            "Billed: $4,800.00",
            "Amount in question: $2,700.00",
            "Potential NSA balance-billing violation",
            "Request QPA disclosure",
        ]:
            self.assertIn(token, out)

    def test_plain_english_summary_raw_fixture(self) -> None:
        proc = subprocess.run(
            [sys.executable, "Health/src/plain_english_summary.py", "Health/fixtures/claim_fixtures.json"],
            cwd=str(ROOT), capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = proc.stdout
        self.assertIn("Claim: EXP-2023-001", out)
        self.assertIn("Billed: $125.00", out)
        self.assertIn("The claim was denied or needs review: other", out)

    def test_make_plain_report_json_receipt_and_markdown(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out_path = Path(td) / "nsa.md"
            proc = subprocess.run(
                [sys.executable, "Health/src/make_plain_report.py", "Health/fixtures/claim_fixtures_nsa_oon.json", "-o", str(out_path), "--json"],
                cwd=str(ROOT), capture_output=True, text=True, check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            receipt = json.loads(proc.stdout)
            self.assertTrue(receipt["ok"])
            self.assertEqual(receipt["records"], 1)
            md = out_path.read_text(encoding="utf-8")
            for token in [
                "# Plain-English Claim Report",
                "**Claim:** EXP-2023-001-NSA",
                "Billed: **$4,800.00**",
                "Amount in question: **$2,700.00**",
                "No Surprises Act",
                "## What to gather",
                "## Safety note",
            ]:
                self.assertIn(token, md)

    def test_make_plain_report_handles_clean_pass(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out_path = Path(td) / "clean.md"
            proc = subprocess.run(
                [sys.executable, "Health/src/make_plain_report.py", "Health/fixtures/claim_fixtures_clean_pass.json", "-o", str(out_path), "--json"],
                cwd=str(ROOT), capture_output=True, text=True, check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            md = out_path.read_text(encoding="utf-8")
            self.assertIn("No problems were listed in this file.", md)
            self.assertIn("Amount in question: **$0.00**", md)


if __name__ == "__main__":
    unittest.main()
