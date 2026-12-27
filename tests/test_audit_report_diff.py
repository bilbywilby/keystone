import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class T(unittest.TestCase):
    def test_diff_detects_change(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td); a=td/'a.json'; b=td/'b.json'; out=td/'d.json'
            a.write_text(json.dumps({"x":1}),encoding='utf-8'); b.write_text(json.dumps({"x":2}),encoding='utf-8')
            r=subprocess.run([sys.executable,str(ROOT/'scripts/audit_report_diff.py'),'--a',str(a),'--b',str(b),'--out',str(out)],capture_output=True,text=True)
            self.assertEqual(r.returncode,2)
            obj=json.loads(out.read_text()); self.assertFalse(obj['equal']); self.assertEqual(len(obj['changed_keys']),1)
if __name__=='__main__': unittest.main()
