import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts' / 'record_pa_source_digest.py'

class TestRecordPaSourceDigest(unittest.TestCase):
    def test_records_and_upserts_url_digest(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td)
            src=td/'source.html'; src.write_text('hello world', encoding='utf-8')
            manifest=td/'source_digests.json'
            manifest.write_text(json.dumps({"schema_version":"1.0.0","kind":"pa_source_digests","files":[],"url_digests":[]}), encoding='utf-8')
            cmd=[sys.executable,str(SCRIPT),'--manifest',str(manifest),'--url','https://example.pa.gov/a','--file',str(src),'--retrieved-at','2026-12-26','--note','n1']
            p=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(p.returncode,0,p.stdout+p.stderr)
            obj=json.loads(p.stdout); self.assertTrue(obj['ok']); self.assertFalse(obj['replaced'])
            m=json.loads(manifest.read_text())
            self.assertEqual(len(m['url_digests']),1)
            self.assertEqual(m['url_digests'][0]['url'],'https://example.pa.gov/a')
            self.assertEqual(m['url_digests'][0]['bytes'],11)
            # upsert same url
            src2=td/'source2.html'; src2.write_text('hello world!', encoding='utf-8')
            p2=subprocess.run([sys.executable,str(SCRIPT),'--manifest',str(manifest),'--url','https://example.pa.gov/a','--file',str(src2),'--retrieved-at','2026-12-27','--note','n2'],capture_output=True,text=True)
            self.assertEqual(p2.returncode,0,p2.stdout+p2.stderr)
            obj2=json.loads(p2.stdout); self.assertTrue(obj2['replaced'])
            m2=json.loads(manifest.read_text())
            self.assertEqual(len(m2['url_digests']),1)
            self.assertEqual(m2['url_digests'][0]['retrieved_at'],'2026-12-27')
            self.assertEqual(m2['url_digests'][0]['bytes'],12)

    def test_rejects_non_https(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td)
            src=td/'s.txt'; src.write_text('x')
            manifest=td/'m.json'; manifest.write_text('{"schema_version":"1.0.0","kind":"pa_source_digests","files":[],"url_digests":[]}')
            p=subprocess.run([sys.executable,str(SCRIPT),'--manifest',str(manifest),'--url','http://example.com','--file',str(src),'--retrieved-at','2026-12-26'],capture_output=True,text=True)
            self.assertNotEqual(p.returncode,0)

if __name__ == '__main__':
    unittest.main()
