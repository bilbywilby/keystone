import json, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts' / 'plan_type_triage.py'
class T(unittest.TestCase):
    def test_erisa(self):
        r=subprocess.run([sys.executable,str(SCRIPT),'--coverage-type','employer_self_funded_erisa'],capture_output=True,text=True)
        self.assertEqual(r.returncode,0)
        obj=json.loads(r.stdout)
        self.assertIn('ERISA', obj['route']['path'])
if __name__=='__main__': unittest.main()
