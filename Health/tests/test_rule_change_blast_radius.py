import json, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts' / 'rule_change_blast_radius.py'

class TestRuleChangeBlastRadius(unittest.TestCase):
    def test_hit(self):
        r=subprocess.run([sys.executable,str(SCRIPT),'--changed','Health/resources/appeal_deadline_reference.json'],capture_output=True,text=True,cwd=ROOT)
        self.assertEqual(r.returncode,0,r.stdout+r.stderr)
        obj=json.loads(r.stdout)
        self.assertEqual(len(obj['hits']),1)

if __name__ == '__main__':
    unittest.main()
