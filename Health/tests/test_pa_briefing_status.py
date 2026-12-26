import json, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts' / 'pa_briefing_status.py'

class TestPaBriefingStatus(unittest.TestCase):
    def test_reports_hold_harmless_elapsed_after_enforcement(self):
        p=subprocess.run([sys.executable,str(SCRIPT),'--as-of','2027-07-01'],capture_output=True,text=True,cwd=ROOT)
        self.assertEqual(p.returncode,0,p.stderr)
        obj=json.loads(p.stdout)
        ma=[x for x in obj['items'] if x['snapshot_id']=='ma-2027-work-req-hold-harmless'][0]
        self.assertIn('hold_harmless_elapsed', ma['notes'])
        self.assertIn('enforcement_reached', ma['notes'])

    def test_reports_not_elapsed_before_window_end(self):
        p=subprocess.run([sys.executable,str(SCRIPT),'--as-of','2027-06-30'],capture_output=True,text=True,cwd=ROOT)
        self.assertEqual(p.returncode,0,p.stderr)
        obj=json.loads(p.stdout)
        ma=[x for x in obj['items'] if x['snapshot_id']=='ma-2027-work-req-hold-harmless'][0]
        self.assertIn('hold_harmless_active_or_upcoming', ma['notes'])

if __name__ == '__main__':
    unittest.main()
