import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

class T(unittest.TestCase):
    def test_eca_flags_ok_when_after_240(self):
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/'o.json'
            r=subprocess.run([sys.executable,str(ROOT/'scripts/eca_501r_timeline.py'),'--first-post-discharge-bill-date','2025-01-01','--eca-date','2026-01-01','--out',str(out)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            self.assertTrue(json.loads(out.read_text())['ok'])

    def test_policy_bisect_picks_old_when_before(self):
        with tempfile.TemporaryDirectory() as td:
            inp=Path(td)/'s.json'; inp.write_text(json.dumps([{"effective_date":"2025-01-01","value":"old"},{"effective_date":"2026-01-01","value":"new"}]),encoding='utf-8')
            r=subprocess.run([sys.executable,str(ROOT/'scripts/policy_snapshot_bisect.py'),'--snapshots',str(inp),'--target-date','2025-06-01'],capture_output=True,text=True)
            self.assertEqual(r.returncode,0)
            self.assertEqual(json.loads(r.stdout)['effective_snapshot']['value'],'old')

    def test_bunching_no_recommendation_under_deductible(self):
        with tempfile.TemporaryDirectory() as td:
            inp=Path(td)/'i.json'; out=Path(td)/'o.json'
            inp.write_text(json.dumps([{"service_date":"2026-01-01","allowed_amount":100}]),encoding='utf-8')
            r=subprocess.run([sys.executable,str(ROOT/'scripts/benefit_bunching_optimizer.py'),'--input',str(inp),'--annual-deductible','1000','--out',str(out)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0)
            self.assertEqual(json.loads(out.read_text())['recommendations'],[])

if __name__=='__main__': unittest.main()
