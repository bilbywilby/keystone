import tempfile
import unittest
from pathlib import Path

from wildcards.wc_api import dispatch, SUPPORTED_ACTIONS
from wildcards.action_registry import ACTION_METADATA

NAMES = [
    "bill_intake","bill_intake_csv","mrf_index_build","mrf_index_lookup","ppdr_packet_build",
    "itemized_demand","relief_triage","collections_defense_kit","cohort_audit","cohort_audit_csv",
    "packet_verify_manifest","case_workspace_init","outcome_library_aggregate",
]


class TestNewWildcardsMegaPack(unittest.TestCase):
    def test_registered(self):
        for n in NAMES:
            self.assertIn(n, SUPPORTED_ACTIONS)
            self.assertIn(n, ACTION_METADATA)

    def test_bill_intake(self):
        out = dispatch('bill_intake', {'lines':[{'code':'99213','billed':'$250.00','dos':'2026-01-01'},{'code':'71046','amount_cents':35000}]})['result']
        self.assertEqual(out['line_count'], 2)
        self.assertEqual(out['lines'][0]['billed_cents'], 25000)

    def test_bill_intake_csv(self):
        out = dispatch('bill_intake_csv', {'csv_text': 'code,billed\n99213,$25.00\n'})['result']
        self.assertEqual(out['line_count'], 1)
        self.assertEqual(out['lines'][0]['billed_cents'], 2500)

    def test_mrf_index_build_lookup(self):
        idx = dispatch('mrf_index_build', {'rows':[{'code':'99213','npi':'1','cash_cents':12000}]})['result']
        self.assertEqual(len(idx['snapshot_sha256']), 64)
        lk = dispatch('mrf_index_lookup', {'index_doc': idx, 'code':'99213','npi':'1'})['result']
        self.assertTrue(lk['found'])
        self.assertEqual(lk['benchmark_cents'], 12000)

    def test_ppdr_packet_build(self):
        out = dispatch('ppdr_packet_build', {'gfe':{'total_cents':10000}, 'final_bill':{'total_cents':60000}})['result']
        self.assertTrue(out['ppdr_eligible'])
        self.assertEqual(out['variance_cents'], 50000)
        self.assertEqual(len(out['packet_sha256']), 64)

    def test_itemized_demand_bilingual(self):
        out = dispatch('itemized_demand', {'provider_name':'X','account_ref':'A1','lang':'es'})['result']
        self.assertIn('Factura', out['text'])
        self.assertIn('Itemized', out['text_en'])

    def test_relief_triage(self):
        out = dispatch('relief_triage', {'billed_cents':60000,'cash_benchmark_cents':20000,'is_nonprofit_hospital':True,'fpl_percent':180,'has_collections':True})['result']
        self.assertIn('CHARITY_CARE_SCREEN', out['tracks'])
        self.assertIn('COLLECTIONS_VALIDATION', out['tracks'])

    def test_collections_defense_kit(self):
        out = dispatch('collections_defense_kit', {'collector':'ABC','account_ref':'A1','notice_date':'2026-01-01'})['result']
        self.assertEqual(out['event_count'], 3)
        self.assertEqual(len(out['head_hash']), 64)

    def test_cohort_audit(self):
        out = dispatch('cohort_audit', {'records':[{'provider':'P','code':'99213','billed_cents':100},{'provider':'P','code':'99213','billed_cents':150}]})['result']
        self.assertEqual(out['flagged_count'], 1)

    def test_outcome_library_k_anonymity(self):
        out = dispatch('outcome_library_aggregate', {'rows':[{'code':'99213','geo_prefix':'PA','settled_delta_cents':100}]*4,'min_k':5})['result']
        self.assertEqual(out['published_count'], 0)
        self.assertEqual(out['suppressed_count'], 1)
        out2 = dispatch('outcome_library_aggregate', {'rows':[{'code':'99213','geo_prefix':'PA','settled_delta_cents':100}]*5,'min_k':5})['result']
        self.assertEqual(out2['published_count'], 1)

    def test_case_workspace_and_packet_verify(self):
        td = tempfile.mkdtemp()
        out = dispatch('case_workspace_init', {'cases_root': td, 'case_id': 'CASE 1'})['result']
        self.assertTrue(Path(out['case_dir']).exists())
        # verify fails with no manifest
        v = dispatch('packet_verify_manifest', {'root': out['case_dir']})['result']
        self.assertFalse(v['ok'])


if __name__ == '__main__':
    unittest.main()
