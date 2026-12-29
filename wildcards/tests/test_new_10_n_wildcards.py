import tempfile, unittest
from pathlib import Path
from wildcards.wc_api import dispatch

class TestNew10N(unittest.TestCase):
    def test_drift_matrix(self):
        out=dispatch('fixture_rule_drift_matrix',{'vectors':[{'action':'to_cents','payload':{'value':'1.00'},'expect':{'cents':100}}]})['result']
        self.assertTrue(out['ok'])
    def test_preflight_policy(self):
        out=dispatch('preflight_policy',{'payload':{'draft_text':'fraudulent scheme','cohort_size':10,'packet_request':{'claim_id_hash':'h','template_id':'A-1','finding_ids':[],'evidence_ids':[],'notes':''}},'policy':{'gatekeeper_block':'block'}})['result']
        self.assertTrue(out['blocked'])
    def test_redaction_proof_verify(self):
        with tempfile.TemporaryDirectory() as td:
            dispatch('pii_safe_export',{'case_id_hash':'c1','record':{'member_id':'M1','note':'ok'},'salt':'0123456789abcdef','out_dir':td})
            out=dispatch('redaction_proof_verify',{'out_dir':td})['result']
            self.assertTrue(out['ok'])
    def test_evidence_completeness_scorecard(self):
        out=dispatch('evidence_completeness_scorecard',{'claim_id_hash':'h','as_of':'2026-03-01','anchors':{'appeal_due':'2026-03-10'},'evidence_present':['eob']})['result']
        self.assertGreater(out['total_score'],0)
    def test_oon_dispute_explainer(self):
        out=dispatch('oon_dispute_explainer',{'billed_cents':50000,'qpa_cents':20000,'plan_paid_cents':15000,'sb1071_cap_cents':10000})['result']
        self.assertEqual(out['result']['disputable_delta_cents'],5000)
        self.assertTrue(any(f['code']=='UNVERIFIED_CONTRACT_TERM' and f['field']=='has_act252_disclosure' for f in out.get('contract_term_flags',[])))
        out2=dispatch('oon_dispute_explainer',{'billed_cents':50000,'qpa_cents':20000,'plan_paid_cents':15000})['result']
        self.assertTrue(any(f['field']=='sb1071_cap_cents' for f in out2.get('contract_term_flags',[])))
    def test_tolling_scenario_simulator(self):
        out=dispatch('tolling_scenario_simulator',{'service_date':'2026-01-10','as_of':'2026-06-01','scenarios':[{'name':'base','toll_days':0},{'name':'tolled','toll_days':30}]})['result']
        self.assertEqual(len(out['scenarios']),2)
    def test_fee_pack_regression_guard(self):
        out=dispatch('fee_pack_regression_guard',{'cases':[{'case_id':'c1','lines':[{'code':'99213','units':2,'billed_cents':20000,'allowed_cents':19000,'paid_cents':15000}]}],'previous':[{'code':'99213','rate_cents':9200}],'current':[{'code':'99213','rate_cents':9500}]})['result']
        self.assertEqual(out['affected_cases'],1)
    def test_bilingual_appeal_pack(self):
        out=dispatch('bilingual_appeal_pack',{'text':'Neutral dispute.','rule_ids':['PA_SOL_4Y'],'cohort_size':10})['result']
        self.assertIn('en', out['templates'])
    def test_audit_trail_timeline_merge(self):
        out=dispatch('audit_trail_timeline_merge',{'claim':{'claim_id':'C1','service_date':'2026-01-01'},'evidence_entries':[{'label':'import'}]})['result']
        self.assertTrue(any(x['kind']=='evidence_checkpoint' for x in out['merged']))
    def test_wildcard_contract_snapshot(self):
        out=dispatch('wildcard_contract_snapshot',{'repo_root':'.','actions':['wc10_replay','to_cents'],'fixture_paths':['wildcards/fixtures/wc_golden_vectors.json']})['result']
        self.assertTrue(out['replay_ok'])
        self.assertIn('snapshot_sha256', out)

    def test_disclosure_preflight_blocks_pii_and_small_cohort(self):
        bad = dispatch('disclosure_preflight', {'text':'Contact me at test@example.com SSN 123-45-6789', 'cohort_size':3, 'min_k':5})['result']
        self.assertFalse(bad['ok'])
        codes = {i.get('code') for i in bad['issues']}
        self.assertIn('PII_DETECTED', codes)
        self.assertIn('K_ANONYMITY_BELOW_MIN', codes)
        ok = dispatch('disclosure_preflight', {'text':'Neutral factual summary.', 'cohort_size':12, 'min_k':5})['result']
        self.assertTrue(ok['ok'])

    def test_statute_window_delta(self):
        out = dispatch('statute_window_delta', {'anchor_date':'2025-01-01','as_of':'2025-12-31','window_days':365,'label':'test'})['result']
        self.assertEqual(out['due_date'], '2026-01-01')
        self.assertEqual(out['days_remaining'], 1)
        self.assertFalse(out['expired'])
        out2 = dispatch('statute_window_delta', {'anchor_date':'2025-01-01','as_of':'2026-01-02','window_days':365})['result']
        self.assertTrue(out2['expired'])
        self.assertEqual(out2['status'], 'expired')

if __name__=='__main__':
    unittest.main()
