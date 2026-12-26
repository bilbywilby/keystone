import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts' / 'verify_pa_source_digests.py'

class TestVerifyPaSourceDigests(unittest.TestCase):
    def test_repo_manifest_passes(self):
        p = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        obj = json.loads(p.stdout)
        self.assertTrue(obj['ok'])
        self.assertGreaterEqual(obj['files_checked'], 1)

    def test_detects_tamper(self):
        import os, shutil
        td = ROOT / ".tmp_test_digests"
        td.mkdir(exist_ok=True)
        try:
            f=td/'a.txt'; f.write_text('hello')
            manifest=td/'m.json'
            manifest.write_text(json.dumps({"schema_version":"1.0.0","kind":"pa_source_digests","files":[{"path":str(f.relative_to(ROOT)),"sha256":"0"*64,"bytes":5}],"url_digests":[]}))
            p = subprocess.run([sys.executable, str(SCRIPT), '--manifest', str(manifest.relative_to(ROOT))], capture_output=True, text=True, cwd=ROOT)
            self.assertEqual(p.returncode, 1)
            obj=json.loads(p.stdout)
            self.assertFalse(obj['ok'])
            self.assertTrue(any(x['code']=='DIGEST_MISMATCH' for x in obj['findings']))
        finally:
            shutil.rmtree(td, ignore_errors=True)

    def test_url_digest_requires_capture_type(self):
        import shutil
        td = ROOT / ".tmp_test_digests2"
        td.mkdir(exist_ok=True)
        try:
            manifest=td/'m.json'
            manifest.write_text(json.dumps({"schema_version":"1.0.0","kind":"pa_source_digests","files":[{"path":"briefings/pa-health-public/2026-12-26.md","sha256":"0"*64,"bytes":1}],"url_digests":[{"url":"https://example.gov/x","content_sha256":"1"*64,"retrieved_at":"2026-12-26"}]}))
            p = subprocess.run([sys.executable, str(SCRIPT), '--manifest', str(manifest.relative_to(ROOT))], capture_output=True, text=True, cwd=ROOT)
            self.assertEqual(p.returncode, 1)
            obj=json.loads(p.stdout)
            self.assertTrue(any(x['code']=='BAD_CAPTURE_TYPE' for x in obj['findings']))
        finally:
            shutil.rmtree(td, ignore_errors=True)

if __name__ == '__main__':
    unittest.main()
