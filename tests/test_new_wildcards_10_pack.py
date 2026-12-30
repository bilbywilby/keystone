import unittest

from wildcards.wc_api import dispatch, SUPPORTED_ACTIONS
from wildcards.action_registry import ACTION_METADATA


class TestNewWildcards10Pack(unittest.TestCase):
    def test_all_registered(self):
        names = [
            "mrf_snapshot_indexer","state_rate_benchmark","itemized_bill_gate_v2","junk_fee_detector",
            "gfe_ppdr_autopack","settlement_offer_planner","coverage_charity_router",
            "dispute_packet_autobuilder","dispute_timeline_ledger","escalation_playbook",
        ]
        for n in names:
            self.assertIn(n, SUPPORTED_ACTIONS)
            self.assertIn(n, ACTION_METADATA)
            self.assertTrue(ACTION_METADATA[n]["en"]["label"])
            self.assertTrue(ACTION_METADATA[n]["es"]["label"])

    def test_mrf_snapshot_indexer_quarantines_and_indexes(self):
        out = dispatch("mrf_snapshot_indexer", {
            "as_of": "2026-12-30",
            "rows": [
                {"npi":"1234567890","code":"99213","cash_cents":10000,"published_at":"2026-01-01","snapshot_sha256":"abc"},
                {"npi":"1234567890","code":"99214","cash_cents":0,"published_at":"2020-01-01"},
            ]
        })["result"]
        self.assertEqual(out["accepted_count"], 1)
        self.assertEqual(out["quarantined_count"], 1)
        self.assertTrue(out["accepted_rows"][0]["key"].startswith("1234567890|99213|"))

    def test_state_rate_benchmark_flags_over_band(self):
        out = dispatch("state_rate_benchmark", {
            "billed_lines":[{"code":"99213","geo":"PA","billed_cents":20000}],
            "benchmark_rows":[{"code":"99213","geo":"PA","benchmark_cents":10000,"source":"state_median","source_version":"2026"}],
        })["result"]
        self.assertEqual(out["over_count"], 1)
        self.assertEqual(out["findings"][0]["status"], "OVER_BENCHMARK")

    def test_itemized_bill_gate_v2(self):
        out = dispatch("itemized_bill_gate_v2", {"lines":[{"code":"99213","billed_cents":10000}]})["result"]
        self.assertEqual(out["status"], "REQUEST_ITEMIZED_BILL")
        self.assertIn("date_of_service", out["findings"][0]["missing_fields"])

    def test_junk_fee_detector(self):
        out = dispatch("junk_fee_detector", {"lines":[{"rev_code":"0450","billed_cents":50000,"description":"Facility fee"}]})["result"]
        self.assertEqual(out["flagged_count"], 1)
        self.assertIn("FACILITY_FEE_REVIEW", out["findings"][0]["flags"])

    def test_gfe_ppdr_autopack(self):
        out = dispatch("gfe_ppdr_autopack", {
            "claim_lines":[{"provider_id":"prov_a","cpt_code":"99213","billed_cents":60000}],
            "gfe_items":[{"provider_id":"prov_a","cpt_code":"99213","estimated_cents":10000}],
            "initial_bill_date":"2026-01-01","evaluation_date":"2026-04-01",
        })["result"]
        self.assertTrue(out["ppdr_eligibility"]["ppdr_eligible"])

    def test_settlement_offer_planner(self):
        out = dispatch("settlement_offer_planner", {
            "account_ref":"A1","provider_or_collector":"Hospital","billed_cents":100000,"medicare_cents":20000,"cash_cents":30000
        })["result"]
        self.assertIn("recommended_counter_cents", out)
        self.assertIn("en", out["letter"])

    def test_coverage_charity_router(self):
        out = dispatch("coverage_charity_router", {
            "section_501r":{"hospital_tax_exempt_501c3":True,"first_post_discharge_statement_date":"2026-06-01","as_of_date":"2026-12-20","eca_actions_taken":["collections"]},
            "fap_profile":{"is_nonprofit":True,"fap_policy_seen":False,"bill_in_collections":True}
        })["result"]
        self.assertEqual(out["route"], "501R_FAP_HOLD")
        self.assertIsNotNone(out["fap_preflight"])

    def test_dispute_packet_autobuilder(self):
        out = dispatch("dispute_packet_autobuilder", {
            "case_id":"CASE1",
            "billed_lines":[{"npi":"1234567890","code":"99213","billed_cents":60000,"units":1,"date_of_service":"2026-01-01"}],
            "reference_rows":[{"npi":"1234567890","code":"99213","cash_cents":10000}],
            "as_of":"2026-02-01","bill_date":"2026-01-01"
        })["result"]
        self.assertEqual(out["case_id"], "CASE1")
        self.assertIn("packet_sha256", out)
        self.assertIsNotNone(out["dispute"]["variance"])
        from wildcards.dispute_packet_autobuilder import verify_packet_sha256, _sha
        self.assertTrue(verify_packet_sha256(out))
        tampered = dict(out); tampered["next_steps"] = ["tampered"]
        self.assertFalse(verify_packet_sha256(tampered))
        tampered2 = dict(out); tampered2["disclaimer"] = "tampered"
        self.assertFalse(verify_packet_sha256(tampered2))
        payload = {k:v for k,v in out.items() if k!="packet_sha256"}
        self.assertEqual(out["packet_sha256"], _sha(payload))

    def test_dispute_timeline_ledger(self):
        out = dispatch("dispute_timeline_ledger", {
            "case_id":"CASE1","events":[{"ts":"2026-01-01","event":"BILL_RECEIVED","note":"got bill"},{"ts":"2026-01-02","event":"DISPUTE_SENT"}]
        })["result"]
        self.assertEqual(out["entry_count"], 2)
        self.assertEqual(out["entries"][1]["prev_hash"], out["entries"][0]["entry_hash"])

    def test_escalation_playbook(self):
        out = dispatch("escalation_playbook", {"itemized_bill_ready":True,"over_benchmark":True,"ppdr_eligible":True})["result"]
        actions = [a["action"] for a in out["actions"]]
        self.assertIn("SEND_WRITTEN_DISPUTE_COUNTER_OFFER", actions)
        self.assertIn("FILE_GFE_PPDR", actions)


if __name__ == "__main__":
    unittest.main()
