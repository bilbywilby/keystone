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

    def test_month_end_clamp_non_leap_and_leap(self):
        p = subprocess.run([sys.executable, str(SCRIPT), '--program','PENNIE','--event','external_review','--notice-date','2025-10-31'], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout)['due_date'], '2026-02-28')
        p2 = subprocess.run([sys.executable, str(SCRIPT), '--program','PENNIE','--event','external_review','--notice-date','2027-10-31'], capture_output=True, text=True)
        self.assertEqual(p2.returncode, 0, p2.stderr)
        self.assertEqual(json.loads(p2.stdout)['due_date'], '2028-02-29')

    def test_observed_holiday_roll_forward(self):
        # 2027-06-05 + 30d = 2027-07-05 (Independence Day observed, 2027-07-04 is Sunday) => rolls to 2027-07-06
        p = subprocess.run([sys.executable, str(SCRIPT), '--program','MEDICAID_MA','--event','eligibility_appeal','--notice-date','2027-06-05','--roll-forward','business_day'], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        o = json.loads(p.stdout)
        self.assertEqual(o['due_date'], '2027-07-05')
        self.assertEqual(o['due_date_adjusted'], '2027-07-06')

    def test_mailbox_rule_model_present(self):
        p = subprocess.run([sys.executable, str(SCRIPT), '--program','MEDICARE_ORIGINAL','--event','qic_reconsideration','--notice-date','2027-01-10'], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        o = json.loads(p.stdout)
        self.assertIn('mailbox_rule_note', o['filing_model'])
        self.assertIn('pa_state_closure_note', o['filing_model'])
        self.assertIn('receipt_presumption_note', o['filing_model'])
        self.assertEqual(o['base_date'], '2027-01-15')  # presumed receipt 5d

    def test_pa_state_closure_dataset_roll_forward(self):
        # Custom closure dataset proves PA/state closure model is consumed (no-network).
        import tempfile, os
        with tempfile.TemporaryDirectory() as td:
            closure = Path(td)/'closures.json'
            closure.write_text('{"schema_version":"1.0.0","kind":"pa_state_closure_reference","closures":[{"date":"2027-02-08","name":"PA test closure","type":"PA_STATE"}]}')
            # 2027-01-08 + 30d = 2027-02-07 (Sun) rolls to 2027-02-08, but PA closure forces 2027-02-09
            p = subprocess.run([sys.executable, str(SCRIPT), '--program','MEDICAID_MA','--event','eligibility_appeal','--notice-date','2027-01-08','--roll-forward','business_day','--closures-file',str(closure)], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            o = json.loads(p.stdout)
            self.assertEqual(o['due_date'], '2027-02-07')
            self.assertEqual(o['due_date_adjusted'], '2027-02-09')
            self.assertEqual(o['extra_closures_loaded'], 1)

    def test_repo_pa_closure_dataset_loads(self):
        closure = ROOT / 'briefings/pa-health-public/pa_state_closures_2026_2027.json'
        self.assertTrue(closure.exists())
        p = subprocess.run([sys.executable, str(SCRIPT), '--program','MEDICAID_MA','--event','eligibility_appeal','--notice-date','2027-01-08','--roll-forward','business_day','--closures-file',str(closure)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        o = json.loads(p.stdout)
        self.assertGreaterEqual(o['extra_closures_loaded'], 1)

    def test_pa_day_after_thanksgiving_reference_closure(self):
        closure = ROOT / 'briefings/pa-health-public/pa_state_closures_2026_2027.json'
        # 2027-10-27 + 30d = 2027-11-26 (Fri, day after Thanksgiving; PA reference closure) -> rolls to 2027-11-29
        p = subprocess.run([sys.executable, str(SCRIPT), '--program','MEDICAID_MA','--event','eligibility_appeal','--notice-date','2027-10-27','--roll-forward','business_day','--closures-file',str(closure)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        o = json.loads(p.stdout)
        self.assertEqual(o['due_date'], '2027-11-26')
        self.assertEqual(o['due_date_adjusted'], '2027-11-29')
        p2 = subprocess.run([sys.executable, str(SCRIPT), '--program','MEDICAID_MA','--event','eligibility_appeal','--notice-date','2027-10-27','--roll-forward','business_day'], capture_output=True, text=True)
        o2 = json.loads(p2.stdout)
        self.assertEqual(o2['due_date_adjusted'], '2027-11-26')  # without PA dataset, Friday is business day

if __name__ == '__main__':
    unittest.main()
