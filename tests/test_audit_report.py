import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

class AuditReportTests(unittest.TestCase):
    def test_builds_report(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td)
            inp=td/'in.json'; outj=td/'out.json'; outm=td/'out.md'
            inp.write_text(json.dumps([{"rating_area":"RA1","payer_bucket":"commercial","carc_code":"CO-45","variance_band":"high","denied":True,"billed_amount":100,"allowed_amount":80,"paid_amount":60,"code":"99213"}]), encoding='utf-8')
            r=subprocess.run([sys.executable,str(ROOT/'scripts/audit_report.py'),'--input',str(inp),'--out-json',str(outj),'--out-md',str(outm),'--k','5'],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            obj=json.loads(outj.read_text())
            self.assertTrue(obj['ok'])
            self.assertIn('denial_radar', obj)
            self.assertTrue(outm.exists())


    def test_dry_run_does_not_write_outputs(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td)
            inp=td/'in.json'; outj=td/'out.json'; outm=td/'out.md'
            inp.write_text(json.dumps([{"carc_code":"CO-45","denied":True,"billed_amount":100,"allowed_amount":80,"paid_amount":60}]), encoding='utf-8')
            r=subprocess.run([sys.executable,str(ROOT/'scripts/audit_report.py'),'--input',str(inp),'--out-json',str(outj),'--out-md',str(outm),'--dry-run'],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            obj=json.loads(r.stdout)
            self.assertTrue(obj['dry_run'])
            self.assertIn('input_sha256', obj['input_hashes'])
            self.assertFalse(outj.exists())
            self.assertFalse(outm.exists())

if __name__=='__main__': unittest.main()
