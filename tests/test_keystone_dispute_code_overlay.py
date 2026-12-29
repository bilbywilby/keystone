import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

class CodeOverlayTests(unittest.TestCase):
    def test_code_overlay_and_vendor_transition(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td)
            bill=td/"bill.json"; bill.write_text(json.dumps({"case_id":"c1","subject_id":"p1","lines":[{"line_id":"ln_001","code":"70553","billed_cents":245000,"anchor_cents":98000}]}),encoding="utf-8")
            salt=td/"salt.bin"; salt.write_bytes(b"0123456789abcdef0123456789abcdef")
            ledger=td/"l.jsonl"; env=dict(os.environ); env["PYTHONDONTWRITEBYTECODE"]="1"
            def run(*args):
                return subprocess.run([sys.executable,'-m','keystone_dispute',*args],cwd=str(ROOT),env=env,text=True,capture_output=True)
            self.assertEqual(run('ingest','--bill',str(bill),'--salt-file',str(salt),'--out',str(ledger)).returncode,0)
            r=run('code-overlay','--ledger',str(ledger),'--line-id','ln_001','--code','70553','--reason','UNBUNDLING','--citation','NCCI')
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            self.assertEqual(run('record-reply','--ledger',str(ledger),'--status','DISPUTE_SENT','--line-id','ln_001').returncode,0)
            r=run('record-reply','--ledger',str(ledger),'--status','VENDOR_REPLY','--line-id','ln_001','--disposition','COUNTER','--counter-offer-cents','120000')
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            v=run('verify','--ledger',str(ledger))
            self.assertEqual(v.returncode,0,v.stdout+v.stderr)
            self.assertTrue(json.loads(v.stdout)['ok'])

if __name__ == '__main__':
    unittest.main()
