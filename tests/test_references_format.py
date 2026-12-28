import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
S=ROOT/'scripts/check_references_format.py'
class T(unittest.TestCase):
    def test_repo_references_format_ok(self):
        r=subprocess.run([sys.executable,str(S),'--references',str(ROOT/'Health/resources/REFERENCES.csv')],capture_output=True,text=True)
        self.assertEqual(r.returncode,0,r.stdout+r.stderr)
        self.assertTrue(json.loads(r.stdout)['ok'])
    def test_detects_duplicate(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'r.csv'; p.write_text('ref_id,doc_type,description,where_to_get\nA,x,y,local\nA,x,y,local\n',encoding='utf-8')
            r=subprocess.run([sys.executable,str(S),'--references',str(p)],capture_output=True,text=True)
            self.assertEqual(r.returncode,1)
            self.assertFalse(json.loads(r.stdout)['ok'])
if __name__=='__main__': unittest.main()
