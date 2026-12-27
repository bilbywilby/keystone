import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts' / 'letter_linter.py'
REFS = ROOT / 'Health' / 'resources' / 'REFERENCES.csv'


class LetterEvidenceHardeningTests(unittest.TestCase):
    def _run(self, text: str, *extra: str) -> subprocess.CompletedProcess:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / 'letter.txt'
            p.write_text(text, encoding='utf-8')
            return subprocess.run([sys.executable, str(SCRIPT), '--file', str(p), *extra], capture_output=True, text=True)

    def test_missing_references_file_fails_closed(self) -> None:
        r = self._run(
            "Hello,\n\nThe claim was denied on 2025-01-15. [REF:REF-EOB]\n\nThank you,\n",
            '--require-citations', '--references', '/nope/REFERENCES.csv',
        )
        self.assertEqual(r.returncode, 1)
        obj = json.loads(r.stdout)
        self.assertFalse(obj['ok'])
        self.assertEqual(obj['findings'][0]['code'], 'REFERENCES_LOAD_ERROR')

    def test_require_citations_without_references_fails_closed(self) -> None:
        r = self._run(
            "Hello,\n\nThe claim was denied on 2025-01-15. [REF:REF-EOB]\n\nThank you,\n",
            '--require-citations',
        )
        self.assertEqual(r.returncode, 1)
        obj = json.loads(r.stdout)
        self.assertEqual(obj['findings'][0]['code'], 'REFERENCES_REQUIRED')

    def test_case_normalized_reference_id_matches(self) -> None:
        r = self._run(
            "Hello,\n\nThe claim was denied on 2025-01-15. [REF:ref-eob]\n\nThank you,\n",
            '--require-citations', '--references', str(REFS),
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        obj = json.loads(r.stdout)
        self.assertTrue(obj['ok'])

    def test_mixed_valid_and_invalid_refs_fail(self) -> None:
        r = self._run(
            "Hello,\n\nThe claim was denied on 2025-01-15. [REF:REF-EOB] [REF:REF-FAKE]\n\nThank you,\n",
            '--require-citations', '--references', str(REFS),
        )
        self.assertEqual(r.returncode, 1)
        obj = json.loads(r.stdout)
        codes = [f['code'] for f in obj['findings']]
        self.assertIn('UNKNOWN_REFERENCE_ID', codes)


if __name__ == '__main__':
    unittest.main()
