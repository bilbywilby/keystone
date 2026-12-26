import json, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts' / 'pa_next_steps.py'

class TestPaNextSteps(unittest.TestCase):
    def test_missed_renewal_contains_90_day_and_sep(self):
        p = subprocess.run([sys.executable, str(SCRIPT), '--event','missed_renewal','--program','MEDICAID_MA','--as-of','2026-12-26'], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        obj = json.loads(p.stdout)
        text = json.dumps(obj, ensure_ascii=False)
        self.assertIn('90 days', text)
        self.assertIn('60 days', text)
        self.assertIn('42 CFR § 435.916', text)
        self.assertIn('Aid Paid Pending', text)

    def test_work_req_has_hold_harmless_dates(self):
        p = subprocess.run([sys.executable, str(SCRIPT), '--event','work_req_notice','--as-of','2026-12-26'], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        obj = json.loads(p.stdout)
        self.assertIn('2027-01-01 through 2027-06-30', json.dumps(obj, ensure_ascii=False))
        self.assertIn('2027-07-01', json.dumps(obj, ensure_ascii=False))

if __name__ == '__main__':
    unittest.main()
