import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PYEXE=sys.executable

def run(*args):
    return subprocess.run([PYEXE, *args], capture_output=True, text=True)

class T(unittest.TestCase):
    def test_deadline_countdown(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td); inp=td/'i.json'; out=td/'o.json'
            inp.write_text(json.dumps({'deadlines':[{'label':'Appeal','due_date':'2026-01-10'},{'label':'Late','due_date':'2025-12-01'}]}),encoding='utf-8')
            r=run(str(ROOT/'scripts/deadline_countdown.py'),'--input',str(inp),'--as-of','2026-01-01','--out',str(out))
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            obj=json.loads(out.read_text()); self.assertEqual(obj['overdue'],1); self.assertEqual(obj['items'][0]['status'],'overdue')

    def test_quarantine_unknown_codes(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td); inp=td/'i.json'; good=td/'g.json'; bad=td/'b.json'
            inp.write_text(json.dumps([{'carc_code':'CO-45','code':'99213'},{'code':'99213'},{'oops':1}]),encoding='utf-8')
            r=run(str(ROOT/'scripts/quarantine_unknown_codes.py'),'--input',str(inp),'--out-good',str(good),'--out-quarantine',str(bad))
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            self.assertEqual(len(json.loads(good.read_text())),1); self.assertEqual(len(json.loads(bad.read_text())),2)

    def test_evidence_gap_matrix(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td); inp=td/'i.json'; out=td/'o.json'
            inp.write_text(json.dumps({'references':['REF-EOB']}),encoding='utf-8')
            r=run(str(ROOT/'scripts/evidence_gap_matrix.py'),'--input',str(inp),'--out',str(out))
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            obj=json.loads(out.read_text()); self.assertIn('REF-BILL', obj['missing'])

    def test_packet_attestation(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td); pkt=td/'pkt'; pkt.mkdir(); (pkt/'a.txt').write_text('hi',encoding='utf-8'); out=td/'o.json'
            r=run(str(ROOT/'scripts/packet_attestation.py'),'--packet-dir',str(pkt),'--out',str(out),'--as-of','2026-01-01')
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            obj=json.loads(out.read_text()); self.assertEqual(obj['file_count'],1); self.assertTrue(obj['root_sha256'])

    def test_glossary_from_codes(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td); inp=td/'i.txt'; out=td/'o.json'
            inp.write_text('This EOB shows an OON charge.',encoding='utf-8')
            r=run(str(ROOT/'scripts/glossary_from_codes.py'),'--input',str(inp),'--out',str(out))
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            terms={e['term'] for e in json.loads(out.read_text())['entries']}; self.assertIn('EOB',terms); self.assertIn('OON',terms)

    def test_claim_timeline(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td); inp=td/'i.json'; oj=td/'o.json'; om=td/'o.md'
            inp.write_text(json.dumps({'events':[{'date':'2026-02-01','label':'B'},{'date':'2026-01-01','label':'A'}]}),encoding='utf-8')
            r=run(str(ROOT/'scripts/claim_timeline.py'),'--input',str(inp),'--out-json',str(oj),'--out-md',str(om))
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            obj=json.loads(oj.read_text()); self.assertEqual(obj['events'][0]['label'],'A'); self.assertTrue(om.exists())

    def test_detect_rule_overlaps(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td); rules=td/'r.json'; out=td/'o.json'
            rules.write_text(json.dumps([
                {"rule_id":"A","authority":"X","severity":"high","effective_from":"2026-01-01","effective_to":"2026-12-31","conditions":{"k":"v"},"outcome":{}},
                {"rule_id":"B","authority":"Y","severity":"high","effective_from":"2026-06-01","effective_to":"2026-12-31","conditions":{"k":"v"},"outcome":{}}
            ]),encoding='utf-8')
            r=run(str(ROOT/'scripts/detect_rule_overlaps.py'),'--rules',str(rules),'--out',str(out))
            self.assertEqual(r.returncode,1); obj=json.loads(out.read_text()); self.assertGreater(obj['overlap_count'],0)

    def test_batch_audit(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td); inp=td/'in'; out=td/'out'; inp.mkdir()
            (inp/'case1.json').write_text(json.dumps([{"carc_code":"CO-45","denied":True,"billed_amount":100,"allowed_amount":80,"paid_amount":60,"rating_area":"RA1","payer_bucket":"commercial","variance_band":"high","code":"99213"}]),encoding='utf-8')
            r=run(str(ROOT/'scripts/batch_audit.py'),'--input-dir',str(inp),'--out-dir',str(out),'--k','5')
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            idx=json.loads((out/'index.json').read_text()); self.assertTrue(idx['ok']); self.assertEqual(idx['count'],1)

    def test_build_appeal_brief(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td); inp=td/'i.json'; out=td/'o.md'
            inp.write_text(json.dumps({"claim_number":"C1","service_date":"2026-01-01","billed_amount":100,"denial_code":"CO-45","references":["REF-EOB"]}),encoding='utf-8')
            r=run(str(ROOT/'scripts/build_appeal_brief.py'),'--input',str(inp),'--out',str(out))
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            t=out.read_text(); self.assertIn('Appeal Brief', t); self.assertIn('CO-45', t)

    def test_source_snapshot_manifest(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td); a=td/'a.txt'; a.write_text('x',encoding='utf-8'); out=td/'o.json'
            r=run(str(ROOT/'scripts/source_snapshot_manifest.py'),'--file',str(a),'--out',str(out))
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            obj=json.loads(out.read_text()); self.assertTrue(obj['ok']); self.assertEqual(obj['count'],1)

if __name__=='__main__': unittest.main()
