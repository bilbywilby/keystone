import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / 'scripts' / 'build_case_bundle.py'
VAL = ROOT / 'scripts' / 'validate_case_bundle.py'

class TestValidateCaseBundle(unittest.TestCase):
    def test_validate_ok(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td)
            (td/'a.txt').write_text('hi')
            bdir=td/'bundle'
            p=subprocess.run([sys.executable,str(BUILD),'--out-dir',str(bdir),'--file','a='+str(td/'a.txt')],capture_output=True,text=True)
            self.assertEqual(p.returncode,0,p.stdout+p.stderr)
            v=subprocess.run([sys.executable,str(VAL),'--bundle-dir',str(bdir)],capture_output=True,text=True)
            self.assertEqual(v.returncode,0,v.stdout+v.stderr)
            obj=json.loads(v.stdout)
            self.assertTrue(obj['ok'])

    def test_detects_tamper(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td)
            (td/'a.txt').write_text('hi')
            bdir=td/'bundle'
            subprocess.run([sys.executable,str(BUILD),'--out-dir',str(bdir),'--file','a='+str(td/'a.txt')],check=True)
            # tamper
            (bdir/'a.txt').write_text('tampered')
            v=subprocess.run([sys.executable,str(VAL),'--bundle-dir',str(bdir)],capture_output=True,text=True)
            self.assertEqual(v.returncode,1)
            self.assertFalse(json.loads(v.stdout)['ok'])

if __name__ == '__main__':
    unittest.main()
