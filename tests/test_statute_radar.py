import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

class T(unittest.TestCase):
    def test_builds_deterministic_snapshot(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td); inp=td/'i.json'; out=td/'o.json'
            inp.write_text(json.dumps({
                "as_of":"2026-12-27",
                "is_spanish": False,
                "items":[
                    {"id":"b","citation":"45 C.F.R. Part 149","category":"NO_SURPRISES_ACT","severity":"WARNING","claim_date_iso":"2026-01-10","deadline_iso":None,"affected_amount_cents":64200},
                    {"id":"a","citation":"42 Pa.C.S. § 5525(a)","category":"SOL_TOLLING","severity":"CRITICAL","claim_date_iso":"2024-03-15","deadline_iso":"2028-03-15","is_tolling_active":True,"affected_amount_cents":184250,"title_en":"Four-year contract limitation","title_es":"Prescripción contractual de cuatro años"}
                ]
            }), encoding='utf-8')
            r=subprocess.run([sys.executable,str(ROOT/'scripts/statute_radar.py'),'--input',str(inp),'--out',str(out)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            obj=json.loads(out.read_text())
            self.assertTrue(obj['ok'])
            self.assertEqual(obj['count'],2)
            # sorted critical first
            self.assertEqual(obj['flags'][0]['id'],'a')
            # days remaining computed deterministically from as_of
            self.assertEqual(obj['flags'][0]['days_remaining'], 444)

    def test_rejects_missing_as_of(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td); inp=td/'i.json'; out=td/'o.json'
            inp.write_text(json.dumps({"items":[]}), encoding='utf-8')
            r=subprocess.run([sys.executable,str(ROOT/'scripts/statute_radar.py'),'--input',str(inp),'--out',str(out)],capture_output=True,text=True)
            self.assertEqual(r.returncode,2)
            self.assertIn('as_of', r.stdout)

if __name__=='__main__': unittest.main()
