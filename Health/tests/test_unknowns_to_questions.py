import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts' / 'unknowns_to_questions.py'

class TestUnknownsToQuestions(unittest.TestCase):
    def test_outputs_questions(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'u.jsonl'
            p.write_text('{"field":"claim.total","question":"What is the total?","severity":"HARD_BLOCK"}\n')
            r=subprocess.run([sys.executable,str(SCRIPT),'--unknowns',str(p),'--format','json'],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            obj=json.loads(r.stdout)
            self.assertEqual(obj['count'],1)
            self.assertIn('total', obj['questions'][0]['question'].lower())

if __name__ == '__main__':
    unittest.main()
