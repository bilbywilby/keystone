import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

class T(unittest.TestCase):
    def test_counterfactual_reprice(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td); inp=td/'i.json'; out=td/'o.json'
            inp.write_text('[{"allowed_amount":100}]',encoding='utf-8')
            r=subprocess.run([sys.executable,str(ROOT/'scripts/counterfactual_reprice.py'),'--input',str(inp),'--from-multiplier','1.0','--to-multiplier','1.05','--out',str(out)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            obj=json.loads(out.read_text()); self.assertEqual(obj['rows'][0]['delta'],5.0)

    def test_outlier_detector(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td); inp=td/'i.json'; out=td/'o.json'
            inp.write_text(json.dumps([{"billed_amount":100},{"billed_amount":110},{"billed_amount":95},{"billed_amount":105},{"billed_amount":5000}]),encoding='utf-8')
            r=subprocess.run([sys.executable,str(ROOT/'scripts/outlier_detector.py'),'--input',str(inp),'--out',str(out)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            self.assertEqual(json.loads(r.stdout)['outliers'],1)

    def test_eca_timeline_flags_premature(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td); out=td/'o.json'
            r=subprocess.run([sys.executable,str(ROOT/'scripts/eca_501r_timeline.py'),'--first-post-discharge-bill-date','2026-01-01','--eca-date','2026-03-01','--out',str(out)],capture_output=True,text=True)
            self.assertEqual(r.returncode,2)
            self.assertFalse(json.loads(out.read_text())['ok'])

    def test_dispute_packet_compile_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td); tpl=td/'t.md'; ctx=td/'c.json'; out=td/'o.md'
            tpl.write_text('Hello {{NAME}} {{DATE}}',encoding='utf-8'); ctx.write_text(json.dumps({'NAME':'Pat'}),encoding='utf-8')
            r=subprocess.run([sys.executable,str(ROOT/'scripts/dispute_packet_compile.py'),'--template',str(tpl),'--context',str(ctx),'--out',str(out)],capture_output=True,text=True)
            self.assertEqual(r.returncode,2)
            self.assertIn('DATE', r.stdout)

    def test_policy_snapshot_bisect(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td); inp=td/'s.json'; inp.write_text(json.dumps([{"effective_date":"2025-01-01","value":"old"},{"effective_date":"2026-01-01","value":"new"}]),encoding='utf-8')
            r=subprocess.run([sys.executable,str(ROOT/'scripts/policy_snapshot_bisect.py'),'--snapshots',str(inp),'--target-date','2026-06-01'],capture_output=True,text=True)
            self.assertEqual(r.returncode,0)
            obj=json.loads(r.stdout); self.assertEqual(obj['effective_snapshot']['value'],'new')

if __name__=='__main__': unittest.main()
