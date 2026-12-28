import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

class T(unittest.TestCase):
    def test_carc_graph_filter(self):
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/'g.json'
            r=subprocess.run([sys.executable,str(ROOT/'scripts/carc_statute_graph.py'),'--out',str(out),'--carc','CO-45'],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            obj=json.loads(out.read_text()); self.assertEqual(len(obj['edges']),1); self.assertEqual(obj['edges'][0]['carc'],'CO-45')

    def test_bunching_optimizer(self):
        with tempfile.TemporaryDirectory() as td:
            inp=Path(td)/'i.json'; out=Path(td)/'o.json'
            inp.write_text(json.dumps([{"service_date":"2026-01-01","allowed_amount":500},{"service_date":"2026-02-01","allowed_amount":600}]),encoding='utf-8')
            r=subprocess.run([sys.executable,str(ROOT/'scripts/benefit_bunching_optimizer.py'),'--input',str(inp),'--annual-deductible','1000','--out',str(out)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            obj=json.loads(out.read_text()); self.assertEqual(obj['by_year']['2026'],1100.0); self.assertEqual(len(obj['recommendations']),1)

    def test_gate_telemetry_aggregator(self):
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/'o.json'
            r=subprocess.run([sys.executable,str(ROOT/'scripts/gate_telemetry_aggregate.py'),'--repo',str(ROOT),'--out',str(out)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            obj=json.loads(out.read_text()); self.assertTrue(obj['ok']); self.assertEqual(obj['repos'][0]['ok'],True)

if __name__=='__main__': unittest.main()
