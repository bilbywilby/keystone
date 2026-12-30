import unittest
from wildcards.wc_api import dispatch, SUPPORTED_ACTIONS
from wildcards.action_registry import ACTION_METADATA

NAMES = ["cash_price_benchmark_gate","charge_code_crosswalk","multi_encounter_cohort","exhibit_hash_binder","statute_packet_router","unbundling_stripper"]

class TestNewWildcards11to20(unittest.TestCase):
    def test_registered(self):
        for n in NAMES:
            self.assertIn(n, SUPPORTED_ACTIONS)
            self.assertIn(n, ACTION_METADATA)

    def test_gate_degrades_to_demand(self):
        out = dispatch('cash_price_benchmark_gate',{'billed_lines':[{'code':'99213','billed_cents':20000}],'benchmark_rows':[]})['result']
        self.assertEqual(out['gate_status'],'ITEMIZED_BILL_DEMAND')

    def test_crosswalk_maps(self):
        out = dispatch('charge_code_crosswalk',{'lines':[{'charge_code':'REV450','billed_cents':100}],'crosswalk':[{'source_code':'REV450','cpt':'99213'}]})['result']
        self.assertEqual(out['lines'][0]['code'],'99213')

    def test_cohort_flags_creep(self):
        out = dispatch('multi_encounter_cohort',{'encounters':[{'facility_npi':'1','code':'99213','date':'2026-01-01','billed_cents':10000},{'facility_npi':'1','code':'99213','date':'2026-06-01','billed_cents':12000}]})['result']
        self.assertEqual(out['flagged_count'],1)

    def test_binder_hash(self):
        out = dispatch('exhibit_hash_binder',{'exhibits':[{'name':'bill.json','content':{'a':1}}]})['result']
        self.assertEqual(len(out['exhibits'][0]['sha256']),64)

    def test_router(self):
        out = dispatch('statute_packet_router',{'has_gfe':True,'nonprofit_501c3':True,'has_collections':True})['result']
        self.assertTrue(any(i['id']=='NSA_GFE_PPDR' for i in out['includes']))

    def test_unbundling_stripper(self):
        out = dispatch('unbundling_stripper',{'lines':[{'code':'99213','charge':'10.00'}],'ptp_pairs':[]})['result']
        self.assertIn('ncci', out)
        self.assertIn('duplicates', out)

if __name__ == '__main__':
    unittest.main()
