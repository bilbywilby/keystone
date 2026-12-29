import unittest

from wildcards.contract_term_flags import (
    CODE_UNVERIFIED,
    apply_bridge_contract_term_flags,
    collect_bridge_contract_term_flags,
)


class TestContractTermFlags(unittest.TestCase):
    def test_all_five_bridges_emit_flags_on_missing_fields(self):
        cases = {
            "dispute_packet_build": {},
            "packet_preflight": {},
            "bridge_deadline_copilot": {},
            "bridge_sol_clock": {},
            "bridge_timeline": {},
        }
        for action, payload in cases.items():
            with self.subTest(action=action):
                base = {"ok": True, "sentinel_cents": 12500}
                flags = collect_bridge_contract_term_flags(action, payload)
                self.assertTrue(flags)
                self.assertTrue(all(f["code"] == CODE_UNVERIFIED for f in flags))
                out = apply_bridge_contract_term_flags(action, payload, dict(base))
                self.assertEqual(out["ok"], True)
                self.assertEqual(out["sentinel_cents"], 12500)
                self.assertTrue(out["contract_term_flags"])

    def test_no_flags_when_key_fields_present(self):
        cases = {
            "dispute_packet_build": {"request": {"evidence_ids": ["e1"]}, "citations": [{"rule_id": "R1"}]},
            "packet_preflight": {"packet_request": {"evidence_ids": ["e1"]}, "clock": {"service_date": "2026-01-01"}},
            "bridge_deadline_copilot": {"anchors": {"appeal_due": "2026-02-01"}, "as_of": "2026-01-01"},
            "bridge_sol_clock": {"claim": {"service_date": "2026-01-01"}},
            "bridge_timeline": {"claim": {"service_date": "2026-01-01"}, "deadlines": {"appeal_due": "2026-02-01"}},
        }
        for action, payload in cases.items():
            with self.subTest(action=action):
                flags = collect_bridge_contract_term_flags(action, payload)
                self.assertEqual(flags, [], (action, flags))

    def test_empty_values_count_as_missing(self):
        flags = collect_bridge_contract_term_flags("dispute_packet_build", {"request": {"evidence_ids": []}, "citations": [], "eob_ref": "   "})
        fields = {f["field"] for f in flags}
        self.assertIn("citations", fields)
        self.assertIn("evidence_ids", fields)

    def test_apply_does_not_mutate_other_keys(self):
        base = {"ok": True, "nested": {"a": 1}}
        out = apply_bridge_contract_term_flags("bridge_sol_clock", {}, dict(base))
        self.assertEqual(out["nested"], {"a": 1})
        self.assertTrue(out["contract_term_flags"])


if __name__ == "__main__":
    unittest.main()
