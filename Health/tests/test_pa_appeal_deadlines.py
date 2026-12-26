import json, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts' / 'pa_appeal_deadlines.py'

class TestPaAppealDeadlines(unittest.TestCase):
    def test_ma_eligibility_notice_date(self):
        p = subprocess.run([sys.executable, str(SCRIPT), '--program','MEDICAID_MA','--event','eligibility_appeal','--notice-date','2027-01-10'], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        o = json.loads(p.stdout)
        self.assertEqual(o['clock_basis'], 'NOTICE_DATE')
        self.assertEqual(o['base_date'], '2027-01-10')
        self.assertEqual(o['due_date'], '2027-02-09')

    def test_medicare_receipt_presumed_5d(self):
        p = subprocess.run([sys.executable, str(SCRIPT), '--program','MEDICARE_ORIGINAL','--event','mac_redetermination','--notice-date','2027-01-10'], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        o = json.loads(p.stdout)
        self.assertEqual(o['clock_basis'], 'RECEIPT_DATE_PRESUMED_5D')
        self.assertEqual(o['base_date'], '2027-01-15')
        self.assertEqual(o['due_date'], '2027-05-15')

    def test_pennie_external_review_4_months(self):
        p = subprocess.run([sys.executable, str(SCRIPT), '--program','PENNIE','--event','external_review','--notice-date','2027-01-31'], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        o = json.loads(p.stdout)
        self.assertEqual(o['due_date'], '2027-05-31')
        self.assertIn('147.136', o['citation'])

    def test_business_day_roll_forward(self):
        p = subprocess.run([sys.executable, str(SCRIPT), '--program','MEDICAID_MA','--event','eligibility_appeal','--notice-date','2027-01-08','--roll-forward','business_day'], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        o = json.loads(p.stdout)
        self.assertEqual(o['due_date'], '2027-02-07')   # Sunday
        self.assertEqual(o['due_date_adjusted'], '2027-02-08')  # Monday

if __name__ == '__main__':
    unittest.main()
