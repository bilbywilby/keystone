import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

class T(unittest.TestCase):
    def test_detects_duplicate_and_amount_anomalies(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td); inp=td/'i.json'; out=td/'o.json'
            inp.write_text(json.dumps([
                {"provider":"P1","service_date":"2026-01-01","billed_amount":100,"allowed_amount":120,"paid_amount":60,"code":"99213"},
                {"provider":"P1","service_date":"2026-01-01","billed_amount":100,"allowed_amount":80,"paid_amount":60,"code":"99213"},
            ]), encoding='utf-8')
            r=subprocess.run([sys.executable,str(ROOT/'scripts/claim_sanity_check.py'),'--input',str(inp),'--out',str(out)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            obj=json.loads(out.read_text())
            codes={f['code'] for f in obj['findings']}
            self.assertIn('ALLOWED_EXCEEDS_BILLED', codes)
            self.assertIn('DUPLICATE_CLAIM_CANDIDATE', codes)

if __name__=='__main__': unittest.main()
