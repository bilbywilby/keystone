import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

class T(unittest.TestCase):
    def test_reprice_csv(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td); inp=td/'i.json'; out=td/'o.json'
            inp.write_text('[{"allowed_amount":100}]',encoding='utf-8')
            r=subprocess.run([sys.executable,str(ROOT/'scripts/counterfactual_reprice_csv.py'),'--input',str(inp),'--from-locality','01','--to-locality','99','--out',str(out)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            obj=json.loads(out.read_text()); self.assertTrue(obj['rows'][0]['delta'] != 0)

    def test_reprice_csv_with_intake_gate(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td); inp=td/'i.json'; out=td/'o.json'; intake=td/'intake'
            inp.write_text('[{"allowed_amount":100}]',encoding='utf-8')
            r=subprocess.run([sys.executable,str(ROOT/'scripts/counterfactual_reprice_csv.py'),'--input',str(inp),'--from-locality','01','--to-locality','99','--out',str(out),'--intake-out',str(intake),'--require-intake-clean'],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            obj=json.loads(out.read_text())
            self.assertTrue(obj['ok'])
            self.assertIn('intake', obj)
            self.assertEqual(obj['intake']['rc'], 0)

    def test_fuzz_check_redaction(self):
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/'f.json'
            r=subprocess.run([sys.executable,str(ROOT/'scripts/claim_fuzz_harness.py'),'--out',str(out),'--check-redaction'],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            obj=json.loads(out.read_text())
            nested=[c for c in obj['cases'] if c['name']=='nested_pii'][0]
            self.assertTrue(nested['redaction_blocked'])

if __name__=='__main__': unittest.main()
