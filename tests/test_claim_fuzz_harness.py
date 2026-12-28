import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
from Health.src.intake_redact import redact_payload

class T(unittest.TestCase):
    def test_fuzz_cases_with_pii_are_redacted(self):
        r=subprocess.run([sys.executable,str(ROOT/'scripts/claim_fuzz_harness.py'),'--out',str(Path(tempfile.gettempdir())/'fuzz.json')],capture_output=True,text=True)
        self.assertEqual(r.returncode,0,r.stdout+r.stderr)
        obj=json.loads(Path(tempfile.gettempdir()+'/fuzz.json').read_text())
        pii_cases=[c for c in obj['cases'] if c['name'] in ('homoglyph_name','zwsp_id','nested_pii')]
        self.assertTrue(pii_cases)
        for c in pii_cases:
            clean, blocked = redact_payload(c['payload'])
            s=json.dumps(clean)
            self.assertTrue(blocked)
            self.assertNotIn('example.test', s)
            self.assertNotIn('MEM\u200b123', s)


    def test_fuzz_packet_gate_no_crash(self):
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/'fuzz.json'
            r=subprocess.run([sys.executable,str(ROOT/'scripts/claim_fuzz_harness.py'),'--out',str(out),'--check-packet-gate'],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            obj=json.loads(out.read_text())
            for c in obj['cases']:
                self.assertIn('packet_gate_rc', c)
                self.assertFalse(c.get('packet_gate_crashed'), c['name'])

if __name__=='__main__': unittest.main()
