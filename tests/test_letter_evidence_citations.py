import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts' / 'letter_linter.py'
REFS = ROOT / 'Health' / 'resources' / 'REFERENCES.csv'


class LetterEvidenceCitationTests(unittest.TestCase):
    def _run(self, text: str, *extra: str) -> subprocess.CompletedProcess:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / 'letter.txt'
            p.write_text(text, encoding='utf-8')
            return subprocess.run(
                [sys.executable, str(SCRIPT), '--file', str(p), *extra],
                capture_output=True,
                text=True,
            )

    def test_factual_line_without_citation_fails_when_required(self) -> None:
        r = self._run(
            "Hello,\n\nThe claim was denied on 2025-01-15 and I was billed $500.00.\n\nThank you,\n",
            '--require-citations',
            '--references', str(REFS),
        )
        self.assertEqual(r.returncode, 1)
        obj = json.loads(r.stdout)
        codes = [f['code'] for f in obj['findings']]
        self.assertIn('FACTUAL_LINE_MISSING_CITATION', codes)

    def test_cited_factual_line_passes(self) -> None:
        r = self._run(
            "Hello,\n\nThe claim was denied on 2025-01-15 and I was billed $500.00. [REF:REF-EOB]\n\nThank you,\n",
            '--require-citations',
            '--references', str(REFS),
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        obj = json.loads(r.stdout)
        self.assertTrue(obj['ok'])
        self.assertTrue(obj['has_citation'])

    def test_unknown_reference_id_fails(self) -> None:
        r = self._run(
            "Hello,\n\nThe claim was denied on 2025-01-15. [REF:REF-NOTREAL]\n\nThank you,\n",
            '--require-citations',
            '--references', str(REFS),
        )
        self.assertEqual(r.returncode, 1)
        obj = json.loads(r.stdout)
        codes = [f['code'] for f in obj['findings']]
        self.assertIn('UNKNOWN_REFERENCE_ID', codes)

    def test_existing_placeholder_behavior_still_blocks(self) -> None:
        r = self._run("Dear [INSERT NAME], we guarantee success. [REF:REF-EOB]\n")
        self.assertEqual(r.returncode, 1)
        obj = json.loads(r.stdout)
        codes = [f['code'] for f in obj['findings']]
        self.assertIn('PLACEHOLDER_LEFT', codes)
        self.assertIn('PROMISE_LANGUAGE', codes)


if __name__ == '__main__':
    unittest.main()
