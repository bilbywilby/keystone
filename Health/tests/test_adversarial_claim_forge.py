import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts' / 'adversarial_claim_forge.py'

class TestAdversarialClaimForge(unittest.TestCase):
    def test_generates(self):
        with tempfile.TemporaryDirectory() as td:
            r=subprocess.run([sys.executable,str(SCRIPT),'--out-dir',td],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            obj=json.loads(r.stdout)
            self.assertTrue(obj['synthetic'])
            self.assertTrue((Path(td)/'boundary_variance_40.json').exists())

if __name__ == '__main__':
    unittest.main()
