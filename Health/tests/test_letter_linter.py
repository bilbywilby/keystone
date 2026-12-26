import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
SCRIPT=ROOT/'scripts'/'letter_linter.py'
class T(unittest.TestCase):
    def test_blocks_placeholder(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'l.txt'; p.write_text('Dear [INSERT NAME], we guarantee success.')
            r=subprocess.run([sys.executable,str(SCRIPT),'--file',str(p)],capture_output=True,text=True)
            self.assertEqual(r.returncode,1)
            obj=json.loads(r.stdout)
            codes=[f['code'] for f in obj['findings']]
            self.assertIn('PLACEHOLDER_LEFT', codes)
            self.assertIn('PROMISE_LANGUAGE', codes)
if __name__=='__main__': unittest.main()
