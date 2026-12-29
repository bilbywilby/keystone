from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from wildcards.wc_api import dispatch


class New10WildcardsTests(unittest.TestCase):
    def test_golden_drift_sentinel(self):
        out = dispatch('golden_drift_sentinel', {'vectors': [
            {'action':'wc06_oon','payload':{'billed_cents':50000,'qpa_cents':20000,'plan_paid_cents':15000,'sb1071_cap_cents':10000},'expect':{'disputable_delta_cents':5000}}
        ]})['result']
        self.assertTrue(out['ok'])
        self.assertEqual(out['failed'], 0)

    def test_packet_preflight(self):
        out = dispatch('packet_preflight', {
            'lines':[{'cpt':'99213','billed_cents':100,'allowed_cents':200}],
            'draft_text':'fraudulent scheme',
            'cohort_size':10,
            'packet_request':{'claim_id_hash':'h','template_id':'A-1','finding_ids':[],'evidence_ids':[],'notes':''}
        })['result']
        self.assertFalse(out['ok'])
        self.assertIn('allowed_exceeds_billed', out['next_actions'])

    def test_pii_safe_export(self):
        with tempfile.TemporaryDirectory() as td:
            out = dispatch('pii_safe_export', {'case_id_hash':'c1','record':{'member_id':'M1','note':'ok'},'salt':'0123456789abcdef','out_dir':td})['result']
            self.assertTrue(out['export_safe'])
            self.assertTrue((Path(td)/'record.redacted.json').exists())
            self.assertTrue((Path(td)/'MANIFEST.sha256').exists())

    def test_deadline_evidence_binder(self):
        out = dispatch('deadline_evidence_binder', {'claim_id_hash':'h1','as_of':'2026-03-01','anchors':{'appeal_due':'2026-03-10'},'evidence_present':['eob']})['result']
        self.assertEqual(out['missing_proof_risk_count'], 1)
        self.assertIn('denial_letter', out['bindings'][0]['missing_evidence'])

    def test_fee_pack_impact(self):
        out = dispatch('fee_pack_impact', {
            'lines':[{'code':'99213','units':2,'billed_cents':20000,'allowed_cents':19000,'paid_cents':15000}],
            'previous':[{'code':'99213','rate_cents':9200}],
            'current':[{'code':'99213','rate_cents':9500}]
        })['result']
        self.assertEqual(out['total_delta_cents'], 600)

    def test_ocr_handoff_queue(self):
        out = dispatch('ocr_handoff_queue', {'items':[{'id':'x1','text':'Total 18.00','dpi':100,'rotation_deg':90},{'id':'x2','text':'ok','dpi':300,'rotation_deg':0}],'salt':'0123456789abcdef'})['result']
        self.assertEqual(out['total'], 2)
        self.assertEqual(out['needs_review'], 1)

    def test_appeal_language_lint(self):
        out = dispatch('appeal_language_lint', {'text':'This is a fraudulent scheme.','rule_ids':['PA_SOL_4Y'],'cohort_size':10})['result']
        self.assertFalse(out['ok'])
        self.assertIn('gatekeeper_failed', out['warnings'])

    def test_pattern_risk_alerts(self):
        out = dispatch('pattern_risk_alerts', {'records':[
            {'entity_hash':'e1','role':'provider','claim_id_hash':'c1','statutes':['X'],'severity':'high'},
            {'entity_hash':'e1','role':'provider','claim_id_hash':'c2','statutes':['X'],'severity':'high'},
        ]})['result']
        self.assertEqual(out['alert_count'], 1)

    def test_evidence_audit_trail(self):
        out = dispatch('evidence_audit_trail', {'mode':'append_checkpoint','entries':[{'event':'import'},{'event':'export'}],'prev_hash':'GENESIS'})['result']
        self.assertTrue(out['ok'])
        r = dispatch('evidence_audit_trail', {'mode':'receipt','items':[{'claim_id':'C1','kind':'eob','sha256':'abc'}],'salt':'test-salt'})['result']
        v = dispatch('evidence_audit_trail', {'mode':'verify_receipt','receipt':r,'salt':'test-salt'})['result']
        self.assertTrue(v['ok'])

    def test_case_replay_pack(self):
        with tempfile.TemporaryDirectory() as td:
            out = dispatch('case_replay_pack', {'out_dir':td, 'vectors':[
                {'action':'wc07_fap','payload':{'household_income_cents':2500000,'fpl_threshold_cents':4000000,'eca_complete':False},'expect':{'fap_eligible':True}}
            ]})['result']
            self.assertTrue(out['replay_ok'])
            self.assertTrue(out['vectors_ok'])
            self.assertTrue((Path(td)/'MANIFEST.sha256').exists())


if __name__ == '__main__':
    unittest.main()
