import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

class T(unittest.TestCase):
    def test_statute_radar_golden(self):
        inp=ROOT/'tests/fixtures/statute_radar_input.json'
        golden=json.loads((ROOT/'tests/fixtures/statute_radar_golden.json').read_text())
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/'out.json'
            r=subprocess.run([sys.executable,str(ROOT/'scripts/statute_radar.py'),'--input',str(inp),'--out',str(out)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            got=json.loads(out.read_text())
            self.assertEqual(got, golden)

    def test_audit_report_golden_structure(self):
        # deterministic given fixed input; verify stable fields
        inp=ROOT/'tests/fixtures/audit_report_input.json'
        with tempfile.TemporaryDirectory() as td:
            outj=Path(td)/'out.json'; outm=Path(td)/'out.md'
            r=subprocess.run([sys.executable,str(ROOT/'scripts/audit_report.py'),'--input',str(inp),'--out-json',str(outj),'--out-md',str(outm),'--k','5','--as-of','2026-01-01'],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            got=json.loads(outj.read_text())
            golden=json.loads((ROOT/'tests/fixtures/audit_report_golden.json').read_text())
            # normalize path
            got['input']=Path(got['input']).name
            golden['input']=Path(golden['input']).name
            self.assertEqual(got, golden)

if __name__=='__main__': unittest.main()
