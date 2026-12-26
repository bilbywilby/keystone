import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts' / 'case_next_steps.py'

class TestCaseNextSteps(unittest.TestCase):
    def test_blocked(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'r.json'; p.write_text('{"status":"BLOCKED"}')
            r=subprocess.run([sys.executable,str(SCRIPT),'--receipt',str(p)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0)
            obj=json.loads(r.stdout)
            self.assertIn('STOP', obj['next_steps'][0])

if __name__ == '__main__':
    unittest.main()
