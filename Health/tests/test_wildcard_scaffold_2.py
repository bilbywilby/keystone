import importlib.util, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'Health' / 'src'

def load(name, deps=None):
    deps = deps or {}
    for k,v in deps.items(): sys.modules[k]=v
    spec = importlib.util.spec_from_file_location(name, SRC / f'{name}.py')
    mod = importlib.util.module_from_spec(spec); sys.modules[name]=mod; spec.loader.exec_module(mod); return mod

class TestWildcardScaffold2(unittest.TestCase):
    def setUp(self):
        self.ul = load('unknowns_ledger')
        self.aq = load('action_queue', {'unknowns_ledger': self.ul})
        self.dm = load('deadline_metadata')
        self.cd = load('contradiction_detector', {'unknowns_ledger': self.ul})

    def _blocker(self, **kw):
        defaults = dict(run_id='run-1', claim_token='tok_4a91c8e20b771f33', rating_area='RA3', artifact_type='EOC', term_domain='COINSURANCE', statute_context=[], blocking_severity='HARD_BLOCK', resolution_status='OPEN', fallback_policy_used='NONE_NO_ZERO_DEFAULT', manifest_sha256='e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855', recorded_at_utc='2026-12-26T07:01:00Z', impacted_line_indices=[0], estimated_exposure_cents=None, vob_prompt_key='outpatient_facility_coinsurance_cap')
        defaults.update(kw); return self.ul.make_blocker(**defaults)

    def test_action_queue_prioritizes_hard_block(self):
        soft = self._blocker(claim_token='tok_8d12f0a93c442e19', blocking_severity='SOFT_BLOCK', artifact_type='SBC', term_domain='COPAY', vob_prompt_key='copay_vs_coinsurance_pos_trigger')
        hard = self._blocker()
        q = self.aq.build_action_queue([soft, hard])
        self.assertEqual(q['status'], 'BLOCKED')
        self.assertEqual(q['items'][0]['severity'], 'HARD_BLOCK')
        self.assertEqual(q['items'][0]['priority'], 1)

    def test_deadline_metadata_no_guessing(self):
        r = self.dm.compute_deadline_metadata(reference_date=None, event_date='2026-01-01', window_days=180, label='appeal')
        self.assertEqual(r['status'], 'UNKNOWN_DATE_OR_WINDOW')
        self.assertFalse(r['legal_advice'])
        r2 = self.dm.compute_deadline_metadata(reference_date='2026-06-30', event_date='2026-01-01', window_days=180, label='appeal')
        self.assertEqual(r2['status'], 'WITHIN_WINDOW')
        self.assertEqual(r2['days_elapsed'], 180)
        self.assertEqual(r2['days_remaining'], 0)

    def test_contradiction_detector_blocks_on_unresolved_hard_block(self):
        b = self._blocker()
        rep = self.cd.detect_contradictions(claim_summary={'billed_cents':1000,'allowed_cents':800,'paid_cents':600,'patient_resp_cents':200}, blockers=[b], packet={'totals_cents':{'billed':1000,'disputed':200}})
        self.assertEqual(rep['status'], 'BLOCKED')
        self.assertTrue(any(f['code']=='EXPORT_BLOCKED_UNRESOLVED_HARD_BLOCK' for f in rep['findings']))

    def test_contradiction_detector_detects_mismatch(self):
        rep = self.cd.detect_contradictions(claim_summary={'billed_cents':1000,'allowed_cents':800,'paid_cents':600,'patient_resp_cents':200}, blockers=[], packet={'totals_cents':{'billed':999,'disputed':200}})
        self.assertTrue(any(f['code']=='BILLED_CENTS_MISMATCH' for f in rep['findings']))

if __name__ == '__main__':
    unittest.main()
