import unittest
from wildcards.wc_api import dispatch


class New10Wave2Tests(unittest.TestCase):
    def test_pack_diff_oracle(self):
        out = dispatch('pack_diff_oracle', {
            'key_fields':['code'],
            'amount_fields':['rate_cents'],
            'old_rows':[{'code':'99213','rate_cents':1000},{'code':'99214','rate_cents':2000}],
            'new_rows':[{'code':'99213','rate_cents':1100},{'code':'99215','rate_cents':3000}],
        })['result']
        self.assertEqual(out['summary']['added'], 1)
        self.assertEqual(out['summary']['removed'], 1)
        self.assertEqual(out['summary']['changed'], 1)
        with self.assertRaises(TypeError):
            dispatch('pack_diff_oracle', {'key_fields':['code'],'amount_fields':['rate_cents'],'old_rows':[{'code':'99213','rate_cents':10.5}],'new_rows':[{'code':'99213','rate_cents':11}]})
        with self.assertRaises(TypeError):
            dispatch('pack_diff_oracle', {'key_fields':['code'],'amount_fields':['rate_cents'],'old_rows':[{'code':'99213','rate_cents':True}],'new_rows':[{'code':'99213','rate_cents':11}]})

    def test_reconciliation_graph(self):
        out = dispatch('reconciliation_graph', {'lines':[{'line_id':'1','billed_cents':1000,'allowed_cents':800,'paid_cents':600,'patient_cents':400}]})['result']
        self.assertTrue(out['ok'])
        out2 = dispatch('reconciliation_graph', {'lines':[{'line_id':'1','billed_cents':1000,'allowed_cents':800,'paid_cents':600,'patient_cents':100}]})['result']
        self.assertFalse(out2['ok'])
        self.assertTrue(any(i['code']=='CONSERVATION_MISMATCH' for i in out2['issues']))
        with self.assertRaises(TypeError):
            dispatch('reconciliation_graph', {'lines':[{'line_id':'1','billed_cents':10.5,'allowed_cents':8,'paid_cents':6,'patient_cents':4}]})
        with self.assertRaises(TypeError):
            dispatch('reconciliation_graph', {'lines':[{'line_id':'1','billed_cents':True,'allowed_cents':8,'paid_cents':6,'patient_cents':4}]})

    def test_tolling_scenario_matrix(self):
        out = dispatch('tolling_scenario_matrix', {'anchor_date':'2025-01-01','as_of':'2025-02-01','scenarios':[{'name':'base','window_days':30,'toll_days':0},{'name':'tolled','window_days':30,'toll_days':10}]})['result']
        self.assertEqual(out['scenarios'][0]['name'],'base')
        self.assertTrue(out['scenarios'][1]['days_remaining'] > out['scenarios'][0]['days_remaining'])

    def test_table_span_normalizer(self):
        html = '<table><tr><th colspan="2">A</th></tr><tr><td>B</td><td>C</td></tr></table>'
        out = dispatch('table_span_normalizer', {'html': html})['result']
        self.assertEqual(out['table_count'], 1)
        self.assertEqual(out['tables'][0]['rows'][0], ['A','A'])

    def test_appeal_packet_compiler(self):
        out = dispatch('appeal_packet_compiler', {'case_id_hash':'h1','lang':'en','facts':['x'],'citations':[{'id':'c1'}],'exhibits':[{'id':'e1','sha256':'abc'}]})['result']
        self.assertTrue(out['ok'])
        self.assertIn('packet_sha256', out)
        bad = dispatch('appeal_packet_compiler', {'case_id_hash':'h1','lang':'en','facts':[],'citations':[],'exhibits':[{'id':'e1'}]})['result']
        self.assertFalse(bad['ok'])

    def test_release_bundle_gate(self):
        # use repo manifest against root
        out = dispatch('release_bundle_gate', {'root':'.','manifest_path':'MANIFEST.sha256'})['result']
        self.assertTrue(out['ok'])
        self.assertGreater(out['checked'], 0)

    def test_release_bundle_gate_rejects_malformed_manifest(self):
        import tempfile, os
        from pathlib import Path
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)/'MANIFEST.sha256'
            p.write_text('not-a-valid-line\n', encoding='utf-8')
            out = dispatch('release_bundle_gate', {'root':td,'manifest_path':str(p)})['result']
            self.assertFalse(out['ok'])
            self.assertTrue(any(i['code']=='MALFORMED_LINE' for i in out['issues']))

    def test_reading_mode(self):
        out = dispatch('reading_mode', {'text':'This is a long sentence that should be wrapped into shorter lines for readability.', 'lang':'en', 'max_line_chars':30})['result']
        self.assertTrue(out['line_count'] >= 2)
        self.assertEqual(out['lang'], 'en')

    def test_contradiction_detector(self):
        out = dispatch('contradiction_detector', {'lines':[{'line_id':'1','billed_cents':1000,'allowed_cents':800,'paid_cents':600,'patient_cents':400,'cpt':'99213','eob_cpt':'99213'}]})['result']
        self.assertTrue(out['ok'])
        bad = dispatch('contradiction_detector', {'lines':[{'line_id':'1','billed_cents':1000,'allowed_cents':800,'paid_cents':600,'patient_cents':100,'cpt':'99213','eob_cpt':'99214','eob_date':'2025-01-01','service_date':'2025-01-02'}]})['result']
        self.assertFalse(bad['ok'])
        codes = {i['code'] for i in bad['issues']}
        self.assertIn('CPT_MISMATCH', codes)
        self.assertIn('EOB_BEFORE_SERVICE', codes)
        with self.assertRaises(TypeError):
            dispatch('contradiction_detector', {'lines':[{'line_id':'1','billed_cents':10.5,'allowed_cents':8,'paid_cents':6,'patient_cents':4}]})
        with self.assertRaises(TypeError):
            dispatch('contradiction_detector', {'lines':[{'line_id':'1','billed_cents':False,'allowed_cents':8,'paid_cents':6,'patient_cents':4}]})

    def test_proof_bundle(self):
        out = dispatch('proof_bundle', {'repo_root':'.','manifest_path':'MANIFEST.sha256','include_snapshot':False})['result']
        self.assertIn('manifest', out)
        self.assertIn('proof_sha256', out)

    def test_packet_export_gate(self):
        ok = dispatch('packet_export_gate', {'case_id_hash':'h','lang':'en','facts':['Neutral fact'],'citations':[],'exhibits':[{'id':'e1','sha256':'abc'}],'text':'Neutral fact','cohort_size':20})['result']
        self.assertTrue(ok['ok'])
        bad = dispatch('packet_export_gate', {'case_id_hash':'h','lang':'en','facts':['email test@example.com'],'citations':[],'exhibits':[{'id':'e1'}],'text':'test@example.com','cohort_size':2})['result']
        self.assertFalse(bad['ok'])

    def test_provenance_completeness_gate(self):
        bad = dispatch('provenance_completeness_gate', {'entries':[{'code':'UNVERIFIED_CONTRACT_TERM','field':'citations','reason_key':'wc.missing_citations'}]})['result']
        self.assertFalse(bad['ok'])
        good = dispatch('provenance_completeness_gate', {'entries':[{'code':'UNVERIFIED_CONTRACT_TERM','field':'citations','reason_key':'wc.missing_citations','provenance':{'artifact_sha256':'a'*64,'extraction_mode':'manual_entry','source_locator':'page:1'}}]})['result']
        self.assertTrue(good['ok'])

    def test_telemetry_export_gate_requires_cohort(self):
        bad = dispatch('telemetry_export_gate', {'text':'safe summary'})['result']
        self.assertFalse(bad['ok'])
        ok = dispatch('telemetry_export_gate', {'text':'safe summary', 'cohort_size':20})['result']
        self.assertTrue(ok['ok'])

    def test_rule_effective_window(self):
        ok = dispatch('rule_effective_window', {'as_of':'2026-01-01','effective_start':'2025-01-01','effective_end':'2026-12-31','rule_id':'R1'})['result']
        self.assertTrue(ok['ok'])
        self.assertEqual(ok['status'], 'IN_WINDOW')
        bad = dispatch('rule_effective_window', {'as_of':'2024-12-31','effective_start':'2025-01-01','rule_id':'R1'})['result']
        self.assertFalse(bad['ok'])
        self.assertEqual(bad['status'], 'BEFORE_EFFECTIVE')

    def test_statutory_window(self):
        out = dispatch('statutory_window', {'statute_id':'42_PaCS_5525_a','effective_from':'1978-01-01','effective_to':None,'sol_days':1460,'date_of_service':'2026-01-01','anchor_date':'2026-01-01'})['result']
        self.assertTrue(out['active_on_date_of_service'])
        self.assertEqual(out['deadline_date'], '2029-12-31')

    def test_vob_term_partition(self):
        out = dispatch('vob_term_partition', {'terms':[{'term_id':'T1','status':'VERIFIED','amount_cents':5000,'citation':'45 CFR 149'},{'term_id':'T2','status':'UNVERIFIED_CONTRACT_TERM','amount_cents':1200,'citation':''}]})['result']
        self.assertTrue(out['ok'])
        self.assertEqual(len(out['verified']),1)
        self.assertEqual(len(out['unverified']),1)
        bad = dispatch('vob_term_partition', {'terms':[{'term_id':'T1','status':'VERIFIED','amount_cents':5000,'citation':''}]})['result']
        self.assertFalse(bad['ok'])

    def test_hmac_scrub(self):
        out = dispatch('hmac_scrub', {'value':'patient-1','salt':'salt'})['result']
        self.assertEqual(len(out['digest']), 16)
        rows = [{'cohort':'A'} for _ in range(5)] + [{'cohort':'B'}]
        out2 = dispatch('hmac_scrub', {'rows':rows,'cohort_key':'cohort','k_min':5})['result']
        self.assertEqual(out2['kept_count'], 5)
        self.assertEqual(out2['suppressed_count'], 1)

    def test_dispute_letter_compose_fail_closed(self):
        lines = [
            '{"term_id":"VOB-1","claim_id":"CLM-1","status":"VERIFIED","amount_cents":15000,"citation":"45 CFR 149.110"}',
            '{"term_id":"VOB-2","claim_id":"CLM-1","status":"UNVERIFIED_CONTRACT_TERM","amount_cents":8000,"citation":""}'
        ]
        out = dispatch('dispute_letter_compose', {'claim_id':'CLM-1','billed_cents':50000,'lines':lines})['result']
        self.assertTrue(out['blocked'])
        self.assertIsNone(out['final_demand_cents'])
        self.assertIn('WITHHELD', out['letter_text'])
        self.assertIn('$500.00', out['letter_text_en'])
        self.assertIn('$500.00', out['letter_text_es'])
        self.assertIn('$80.00', out['letter_text_en'])
        self.assertIn('$80.00', out['letter_text_es'])
        ok = dispatch('dispute_letter_compose', {'claim_id':'CLM-2','billed_cents':42000,'lines':['{"term_id":"VOB-1","claim_id":"CLM-2","status":"VERIFIED","amount_cents":12000,"citation":"40 P.S. 991"}']})['result']
        self.assertFalse(ok['blocked'])
        self.assertEqual(ok['final_demand_cents'], 30000)
        self.assertIn('$300.00', ok['letter_text_en'])
        self.assertIn('$300.00', ok['letter_text_es'])
        with self.assertRaises(TypeError):
            dispatch('dispute_letter_compose', {'claim_id':'CLM-3','billed_cents':100,'lines':['{"term_id":"VOB-1","status":"VERIFIED","amount_cents":12.5,"citation":"x"}']})

    def test_new_direct_pay_actions(self):
        m = dispatch('counter_offer_matrix', {'billed_cents':50000,'posted_cash_cents':30000,'state_median_cents':35000})['result']
        self.assertTrue(m['ok'])
        self.assertEqual(m['lowest_reference']['source'], 'posted_cash')
        c = dispatch('coding_overlay_check', {'lines':[{'line_id':'1','code':'99213','date_of_service':'2026-01-01','units':1,'modifiers':[]},{'line_id':'2','code':'99213','date_of_service':'2026-01-01','units':1,'modifiers':[]}]})['result']
        self.assertTrue(any(i['code']=='DUPLICATE_LINE_SUSPECT' for i in c['issues']))
        g = dispatch('dispute_preflight_gate', {'lines':[{'line_id':'1','billed_cents':15000,'benchmark_cents':10000}],'benchmark_source':'posted','benchmark_date':'2026-01-01','text':'ok','cohort_size':20,'min_k':11})['result']
        self.assertTrue(g['ready_to_compile'])

    def test_itemized_bill_completeness_npi_validation(self):
        bad = dispatch('itemized_bill_completeness', {'claim_id':'C1','provider_npi':'12345','lines':[{'line_id':'1','code':'99213','billed_cents':100,'units':1,'date_of_service':'2026-01-01'}]})['result']
        self.assertFalse(bad['ok'])
        self.assertTrue(any(i['code']=='INVALID_PROVIDER_NPI' for i in bad['issues']))
        bad_luhn = dispatch('itemized_bill_completeness', {'claim_id':'C1','provider_npi':'1234567890','lines':[{'line_id':'1','code':'99213','billed_cents':100,'units':1,'date_of_service':'2026-01-01'}]})['result']
        self.assertFalse(bad_luhn['ok'])
        self.assertTrue(any(i['code']=='INVALID_PROVIDER_NPI' for i in bad_luhn['issues']))
        ok = dispatch('direct_pay_audit_pack', {'claim_id':'C1','provider_name':'Clinic','lines':[{'line_id':'1','code':'99213','date_of_service':'2026-01-01','units':1,'billed_cents':15000,'benchmark_cents':10000}],'benchmark_source':'posted','benchmark_date':'2026-01-01','text':'ok','cohort_size':20,'min_k':11,'lang':'en'})['result']
        self.assertTrue(ok['completeness']['ok'])

    def test_more_direct_pay_actions(self):
        r = dispatch('reference_ceiling', {'snapshot_source':'mrf','snapshot_date':'2026-01-01','lines':[{'line_id':'1','code':'99213','billed_cents':15000}],'posted_cash_rates':[{'code':'99213','cents':9000}],'state_median_rates':[{'code':'99213','cents':10000}]})['result']
        self.assertTrue(r['source_verified']); self.assertEqual(r['lines'][0]['lowest_reference_source'],'posted_cash')
        r = dispatch('itemized_bill_completeness', {'claim_id':'C1','provider_npi':'1234567893','lines':[{'line_id':'1','code':'99213','billed_cents':100,'units':1,'date_of_service':'2026-01-01'}]})['result']
        self.assertTrue(r['ok'])
        r = dispatch('counter_offer_outcome_simulator', {'billed_cents':50000,'posted_cash_cents':30000,'reference_ceiling_cents':33000})['result']
        self.assertEqual(r['lowest_option']['option'],'posted_cash')
        r = dispatch('fap_eligibility_preflight', {'is_nonprofit':True,'fap_policy_seen':False})['result']
        self.assertFalse(r['ok'])
        r = dispatch('facility_fee_anomaly', {'lines':[{'line_id':'1','code':'99213','date_of_service':'2026-01-01','billed_cents':100,'description':'facility fee'}]})['result']
        self.assertTrue(any(i['code']=='FACILITY_FEE_REVIEW' for i in r['issues']))
        r = dispatch('dispute_timeline_packet', {'case_id':'C1','events':[{'ts_utc':'2026-01-01T00:00:00Z','event_type':'DISPUTE_SENT','dispute_hold_until':'2026-02-01'}]})['result']
        self.assertTrue(r['has_hold'])
        r = dispatch('advocate_handoff_summary', {'case_id':'C1','flagged_lines':[{'line_id':'1'}],'total_billed_cents':50000,'total_target_cents':30000,'citation_ids':['CIT-1'],'evidence_hashes':['abc'],'next_steps':['verify']})['result']
        self.assertFalse(r['contains_raw_pii'])

    def test_cash_rate_snapshot_diff(self):
        r = dispatch('cash_rate_snapshot_diff', {'snapshot_source':'hospital_mrf','snapshot_date':'2026-01-01','threshold_pct':10,'lines':[{'line_id':'1','code':'99213','billed_cents':15000}],'posted_rates':[{'code':'99213','posted_cash_cents':10000}]})['result']
        self.assertTrue(r['ok']); self.assertEqual(r['flagged_count'],1); self.assertIn('snapshot_sha256', r)

    def test_direct_pay_audit_pack(self):
        r = dispatch('direct_pay_audit_pack', {'claim_id':'C1','provider_npi':'1234567893','lines':[{'line_id':'1','code':'99213','date_of_service':'2026-01-01','units':1,'billed_cents':15000,'benchmark_cents':10000}],'benchmark_source':'posted','benchmark_date':'2026-01-01','text':'ok','cohort_size':20,'min_k':11,'lang':'en'})['result']
        self.assertTrue(r['ok'])
        self.assertIn('benchmark', r)
        self.assertIn('coding_overlay', r)
        self.assertIn('completeness', r)
        self.assertIn('facility_fee_anomalies', r)
        self.assertNotIn('pa_fap_escalation', r)
        r2 = dispatch('direct_pay_audit_pack', {'claim_id':'C1','provider_npi':'1234567893','lines':[{'line_id':'1','code':'99213','date_of_service':'2026-01-01','units':1,'billed_cents':15000,'benchmark_cents':10000}],'benchmark_source':'posted','benchmark_date':'2026-01-01','text':'ok','cohort_size':20,'min_k':11,'lang':'en','household_size':1,'annual_income_cents':1596000,'anchor_rate_cents':10000})['result']
        self.assertIn('pa_fap_escalation', r2)
        self.assertEqual(r2['pa_fap_escalation']['fap']['tier'], 'FREE_CARE')

    def test_direct_pay_audit_pack_shadow_lines(self):
        base = {'claim_id':'C1','provider_npi':'1234567893','lines':[{'line_id':'1','code':'99213','date_of_service':'2026-01-01','units':1,'billed_cents':15000,'benchmark_cents':10000}],'benchmark_source':'posted','benchmark_date':'2026-01-01','text':'ok','cohort_size':20,'min_k':11,'lang':'en'}
        r = dispatch('direct_pay_audit_pack', base)['result']
        self.assertNotIn('shadow_eob_reprice', r)
        r2 = dispatch('direct_pay_audit_pack', dict(base, shadow_lines=[{'line_id':'S1','code':'99214','units':1,'billed_total_cents':11000,'benchmarks':{'STATE_MEDIAN':10000}}], shadow_threshold_bps=1000))['result']
        self.assertIn('shadow_eob_reprice', r2)
        self.assertEqual(r2['shadow_eob_reprice']['lines'][0]['status_code'], 'WITHIN_THRESHOLD')

    def test_dispute_letter_compose_statute_warning(self):
        lines = ['{"term_id":"VOB-1","claim_id":"CLM-7","status":"UNVERIFIED_CONTRACT_TERM","amount_cents":7500,"citation":""}']
        out = dispatch('dispute_letter_compose', {'claim_id':'CLM-7','billed_cents':30000,'lines':lines,'statute_window':{'statute_id':'PA_APPEAL_180D','effective_from':'2020-01-01','effective_to':None,'sol_days':180,'date_of_service':'2025-01-01','anchor_date':'2025-01-01','evaluation_date':'2026-12-29'}})['result']
        self.assertTrue(out['blocked'])
        self.assertTrue(out['statute_eval']['expired'])
        self.assertIn('EXPIRED_WINDOW', out['letter_text_en'])
        self.assertIn('EXPIRED_WINDOW', out['letter_text_es'])
        self.assertEqual(out['receipt']['locales'], ['en','es'])
        self.assertEqual(out['receipt']['ledger_sha256'], out['ledger_sha256'])

    def test_case_next_steps(self):
        out = dispatch('case_next_steps', {'lang':'en','blocked':True,'unverified_term_ids':['VOB-2'],'missing_evidence':True,'expired_window':True})['result']
        self.assertEqual(out['lang'], 'en')
        self.assertGreaterEqual(out['step_count'], 4)
        self.assertIn('not legal advice', out['disclaimer'].lower())
        es = dispatch('case_next_steps', {'lang':'es','blocked':True,'unverified_term_ids':['VOB-2']})['result']
        self.assertEqual(es['lang'], 'es')
        self.assertIn('no asesoría legal', es['disclaimer'].lower())

    def test_direct_pay_benchmark(self):
        out = dispatch('direct_pay_benchmark', {'threshold_pct':10,'benchmark_source':'hospital_posted_price','benchmark_date':'2026-01-01','lines':[{'line_id':'1','code':'99213','billed_cents':15000,'benchmark_cents':10000},{'line_id':'2','code':'71046','billed_cents':10000,'benchmark_cents':10000}]})['result']
        self.assertTrue(out['ok'])
        self.assertTrue(out['source_verified'])
        self.assertEqual(out['flagged_count'], 1)
        self.assertTrue(out['lines'][0]['over_threshold'])
        self.assertFalse(out['lines'][1]['over_threshold'])
        bad = dispatch('direct_pay_benchmark', {'threshold_pct':10,'lines':[{'line_id':'1','billed_cents':15000,'benchmark_cents':10000}]})['result']
        self.assertFalse(bad['ok'])
        self.assertFalse(bad['source_verified'])

    def test_direct_pay_dispute_draft(self):
        out = dispatch('direct_pay_dispute_draft', {'claim_id':'CLM-DP-1','threshold_pct':10,'benchmark_source':'hospital_posted_price','benchmark_date':'2026-01-01','lines':[{'line_id':'1','code':'99213','billed_cents':15000,'benchmark_cents':10000}]})['result']
        self.assertEqual(out['benchmark']['flagged_count'], 1)
        self.assertEqual(len(out['dispute_letter_compose_skeleton']['lines']), 1)
        self.assertIn('next_steps', out)

    def test_direct_pay_benchmark_dual_ceiling(self):
        out = dispatch('direct_pay_benchmark', {'threshold_pct':10,'benchmark_source':'posted+fmv','benchmark_date':'2026-01-01','lines':[{'line_id':'1','billed_cents':15000,'posted_cash_cents':12000,'fmv_cents':10000}]})['result']
        self.assertEqual(out['lines'][0]['benchmark_basis'], 'fmv')
        self.assertEqual(out['lines'][0]['benchmark_cents'], 10000)
        self.assertTrue(out['lines'][0]['over_threshold'])

    def test_duplicate_line_detector(self):
        r = dispatch('duplicate_line_detector', {'lines':[
            {'line_id':'1','code':'99213','date_of_service':'2026-01-01','units':1,'billed_cents':10000},
            {'line_id':'2','code':'99213','date_of_service':'2026-01-01','units':1,'billed_cents':10000},
            {'line_id':'3','code':'J2001','date_of_service':'2026-01-01','units':99,'billed_cents':5000},
        ]})['result']
        self.assertFalse(r['ok'])
        self.assertEqual(r['duplicate_count'], 1)
        codes = [i['code'] for i in r['issues']]
        self.assertIn('DUPLICATE_LINE', codes)
        self.assertIn('SUSPICIOUS_UNITS', codes)

    def test_pa_fap_escalation(self):
        r = dispatch('pa_fap_escalation', {
            'household_size': 4,
            'annual_income_cents': 3300000,  # 100% FPL for size 4 (2026)
            'billed_cents': 500000,
            'anchor_rate_cents': 200000,
            'free_care_max_fpl_pct': 200,
            'discount_max_fpl_pct': 400,
            'hospital_responded': False,
            'days_since_initial_dispute': 45,
        })['result']
        self.assertTrue(r['ok'])
        self.assertEqual(r['fap']['fpl_benchmark_cents'], 3300000)
        self.assertEqual(r['fap']['tier'], 'FREE_CARE')
        self.assertEqual(r['fap']['estimated_max_payable_cents'], 0)
        self.assertTrue(r['fap']['medicaid_expansion_138_eligible'])
        self.assertEqual(r['escalation']['primary_agency'], 'PA_ATTORNEY_GENERAL_HEALTH_CARE')
        # fail-closed: bool is not valid cents
        with self.assertRaises(ValueError):
            dispatch('pa_fap_escalation', {'household_size':1,'annual_income_cents':True,'billed_cents':100,'anchor_rate_cents':100})

    def test_itemized_bill_gate_blocks_and_emits_demand(self):
        r = dispatch('itemized_bill_gate', {'claim_id':'C1','provider_name':'Clinic','lines':[]})['result']
        self.assertFalse(r['ok'])
        self.assertTrue(r['blocked'])
        self.assertEqual(r['status'], 'BLOCKED_NEEDS_ITEMIZED_BILL')
        self.assertEqual(r['demand_template']['template'], 'ITEMIZED_BILL_DEMAND_AND_HOLD')
        ok = dispatch('itemized_bill_gate', {'claim_id':'C1','provider_npi':'1234567893','lines':[{'line_id':'1','code':'99213','billed_cents':100,'units':1,'date_of_service':'2026-01-01'}]})['result']
        self.assertTrue(ok['ok'])
        self.assertIsNone(ok['demand_template'])

    def test_shadow_eob_reprice_action_fail_closed(self):
        r = dispatch('shadow_eob_reprice', {'lines':[{'line_id':'L1','code':'99214','units':1,'billed_total_cents':11000,'benchmarks':{'STATE_MEDIAN':10000}}],'threshold_bps':1000})['result']
        self.assertEqual(r['summary']['flagged_count'], 0)
        with self.assertRaises(ValueError):
            dispatch('shadow_eob_reprice', {'lines':[{'line_id':'L1','code':'99214','units':1,'billed_total_cents':True,'benchmarks':{'STATE_MEDIAN':10000}}]})

    def test_episode_rollup(self):
        r = dispatch('episode_rollup', {'lines':[
            {'line_id':'1','claim_id':'C1','date_of_service':'2026-01-01','provider_npi':'1234567893','code':'99213','billed_cents':10000},
            {'line_id':'2','claim_id':'C1','date_of_service':'2026-01-01','provider_npi':'1234567893','code':'71046','billed_cents':5000},
            {'line_id':'3','claim_id':'C1','date_of_service':'2026-01-02','provider_npi':'1982736450','code':'99213','billed_cents':7000},
        ]})['result']
        self.assertTrue(r['ok'])
        self.assertEqual(r['episode_count'], 2)
        self.assertEqual(r['total_billed_cents'], 22000)
        self.assertEqual(r['episodes'][0]['total_billed_cents'], 15000)

    def test_direct_pay_vs_oon_diff(self):
        out = dispatch('direct_pay_vs_oon_diff', {'claim_id':'CLM-DP-2','billed_cents':500000,'qpa_cents':200000,'plan_paid_cents':150000,'sb1071_cap_cents':100000,'has_act252_disclosure':False,'threshold_pct':10,'benchmark_source':'hospital_posted_price','benchmark_date':'2026-01-01','lines':[{'line_id':'1','code':'99213','billed_cents':500000,'benchmark_cents':300000}]})['result']
        self.assertIn('direct_pay_benchmark', out)
        self.assertIn('oon_exposure', out)
        self.assertEqual(out['comparison']['oon_protected_liability_cents'], 100000)
        self.assertEqual(out['offer_tiers_cents']['benchmark_cents'], 300000)
        self.assertTrue(any(i['code']=='OON_TERMS_REQUIRE_VERIFICATION' for i in out['issues']))


if __name__ == '__main__':
    unittest.main()
