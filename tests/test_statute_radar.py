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

    def test_rule_and_eca_integration(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td); inp=td/'i.json'; out=td/'o.json'
            inp.write_text(json.dumps({
                "as_of":"2026-12-27",
                "rules":[{"rule_id":"PA-SOL-CONTRACT-4Y","authority":"42 Pa.C.S. § 5525(a)(8)","severity":"high","effective_from":"2014-07-01","effective_to":None,"conditions":{"state":"PA","claim_kind":"written_contract"},"outcome":{"sol_years":4,"severity":"WARNING"}}],
                "facts":{"state":"PA","claim_kind":"written_contract","claim_date_iso":"2026-06-01","affected_amount_cents":10000,"category":"SOL_TOLLING"},
                "eca":{"first_post_discharge_bill_date":"2026-01-01","eca_date":"2026-03-01","affected_amount_cents":5000},
                "items":[]
            }), encoding='utf-8')
            r=subprocess.run([sys.executable,str(ROOT/'scripts/statute_radar.py'),'--input',str(inp),'--out',str(out)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            obj=json.loads(out.read_text())
            ids={f['id'] for f in obj['flags']}
            self.assertIn('rule-PA-SOL-CONTRACT-4Y', ids)
            self.assertIn('eca-501r', ids)
            eca=[f for f in obj['flags'] if f['id']=='eca-501r'][0]
            self.assertEqual(eca['severity'],'CRITICAL')
            self.assertTrue(eca['is_tolling_active'])


    def test_golden_deterministic_output(self):
        # fixed input -> fixed key output fields (golden-style)
        with tempfile.TemporaryDirectory() as td:
            td=Path(td); inp=td/'i.json'; out=td/'o.json'
            payload={"as_of":"2026-01-01","items":[{"id":"nsa-1","citation":"45 C.F.R. Part 149","category":"NO_SURPRISES_ACT","severity":"WARNING","claim_date_iso":"2025-12-15","deadline_iso":"2026-01-15","affected_amount_cents":5005,"title_en":"NSA check","title_es":"Chequeo NSA","summary_en":"Check QPA","summary_es":"Revise QPA"}]}
            inp.write_text(json.dumps(payload), encoding='utf-8')
            r=subprocess.run([sys.executable,str(ROOT/'scripts/statute_radar.py'),'--input',str(inp),'--out',str(out)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            obj=json.loads(out.read_text())
            self.assertEqual(obj['as_of'],'2026-01-01')
            self.assertEqual(obj['flags'][0]['days_remaining'],14)
            self.assertEqual(obj['flags'][0]['affected_amount_cents'],5005)
            self.assertEqual(obj['flags'][0]['category'],'NO_SURPRISES_ACT')

if __name__=='__main__': unittest.main()
