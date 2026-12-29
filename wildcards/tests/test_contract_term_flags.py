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


class TestContractTermFlagReasonKeys(unittest.TestCase):
    def test_reason_keys_present_and_well_formed(self):
        import re
        from wildcards.contract_term_flags import collect_bridge_contract_term_flags
        pat = re.compile(r"^[a-z0-9_]+(?:\.[a-z0-9_]+)*$")
        actions = ["dispute_packet_build","packet_preflight","bridge_deadline_copilot","bridge_sol_clock","bridge_timeline"]
        for action in actions:
            for f in collect_bridge_contract_term_flags(action, {}):
                rk = f.get("reason_key")
                self.assertIsInstance(rk, str, (action, f))
                self.assertRegex(rk, pat, (action, f))

    def test_reason_key_registry_drift_guard(self):
        from wildcards.contract_term_flags import collect_bridge_contract_term_flags
        from wildcards.reason_key_registry import REASON_KEY_REGISTRY, SUPPORTED_GLOSS_LANGS
        actions = ["dispute_packet_build","packet_preflight","bridge_deadline_copilot","bridge_sol_clock","bridge_timeline"]
        used = set()
        for action in actions:
            for f in collect_bridge_contract_term_flags(action, {}):
                used.add(f["reason_key"])
        self.assertEqual(used, set(REASON_KEY_REGISTRY.keys()))
        self.assertEqual(list(REASON_KEY_REGISTRY.keys()), sorted(REASON_KEY_REGISTRY.keys()))
        for key, langs in REASON_KEY_REGISTRY.items():
            self.assertEqual(set(langs.keys()), set(SUPPORTED_GLOSS_LANGS), key)
            for lang in SUPPORTED_GLOSS_LANGS:
                self.assertTrue(langs[lang].strip(), (key, lang))

    def test_check_wc_contract_require_reason_key_flag(self):
        import subprocess, sys
        from pathlib import Path
        root = Path(__file__).resolve().parents[2]
        proc = subprocess.run([sys.executable, str(root / 'scripts/check_wc_contract.py'), '--require-reason-key'], text=True, capture_output=True, cwd=str(root))
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn('wc_contract_check: ok', proc.stdout)
