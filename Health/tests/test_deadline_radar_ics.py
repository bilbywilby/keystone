import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts' / 'deadline_radar_ics.py'

class TestDeadlineRadarICS(unittest.TestCase):
    def test_generates_ics(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td)
            inp=td/'d.json'; out=td/'d.ics'
            inp.write_text(json.dumps({'events':[{'summary':'Appeal due','date':'2026-08-01','description':'test'}]}))
            r=subprocess.run([sys.executable,str(SCRIPT),'--input',str(inp),'--out',str(out)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            t=out.read_text()
            self.assertIn('BEGIN:VCALENDAR', t)
            self.assertIn('SUMMARY:Appeal due', t)

if __name__ == '__main__':
    unittest.main()
