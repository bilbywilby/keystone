import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; S=ROOT/'scripts/check_appeal_required_fields.py'
class T(unittest.TestCase):
    def test_blocks_missing(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'i.json'; p.write_text(json.dumps({"claim_number":"X"}),encoding='utf-8')
            r=subprocess.run([sys.executable,str(S),'--input',str(p)],capture_output=True,text=True)
            self.assertEqual(r.returncode,1); self.assertFalse(json.loads(r.stdout)['ok'])
    def test_passes_complete(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'i.json'; p.write_text(json.dumps({"claim_number":"X","service_date":"2026-01-01","billed_amount":100,"denial_code":"CO-45"}),encoding='utf-8')
            r=subprocess.run([sys.executable,str(S),'--input',str(p)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0); self.assertTrue(json.loads(r.stdout)['ok'])
if __name__=='__main__': unittest.main()
