import json
import unittest
from datetime import date
from pathlib import Path

from wildcards import (
    bundle_attest,
    dispute_compiler,
    drift_sentinel,
    outbox,
    pii_guard,
    pricing_explain,
    repro_check,
    statute_graph,
    triage_view,
)

class TestWildcards(unittest.TestCase):
    def test_01_statute_graph(self):
        actions = statute_graph.resolve_actions(["CO-96"], date(2026, 12, 1))
        self.assertEqual(actions[0]["node_id"], "NSA_IDR")

    def test_02_adversarial_fixture_loads(self):
        data = json.loads((Path("wildcards/fixtures/adversarial_eob.json")).read_text(encoding="utf-8"))
        self.assertEqual(len(data["cases"]), 3)

    def test_03_bundle_diff(self):
        d = bundle_attest.diff_manifests({"a": "1", "b": "2"}, {"b": "3", "c": "4"})
        self.assertEqual(d, {"added": ["c"], "removed": ["a"], "changed": ["b"]})

    def test_04_pii_redaction(self):
        clean, q = pii_guard.redact_record({"note": "SSN 123-45-6789"}, b"test-salt")
        self.assertTrue(q)
        self.assertNotIn("123-45-6789", clean["note"])

    def test_05_dispute_compiler_bilingual(self):
        en = dispute_compiler.compile_packet("CLM-1", ["45 C.F.R. § 149.510"], lang="en")
        es = dispute_compiler.compile_packet("CLM-1", ["45 C.F.R. § 149.510"], lang="es")
        self.assertIn("UNVERIFIED_CONTRACT_TERM", en["body"])
        self.assertIn("Disputa Formal", es["body"])

    def test_06_pricing_outlier_proof(self):
        res = pricing_explain.outlier_proof("250.00", ["150.00", "152.00", "155.00", "158.00", "160.00"])
        self.assertTrue(res["flagged_consensus"])

    def test_07_offline_outbox_conflict(self):
        ob = outbox.OfflineOutbox()
        self.assertTrue(ob.append("k1", {"v": 1}))
        self.assertFalse(ob.append("k1", {"v": 2}))
        self.assertEqual(len(ob.conflicts), 1)

    def test_08_drift_sentinel(self):
        r = drift_sentinel.evaluate_rule_pack("1.3", "2026-01-01", "2026-06-30", date(2026, 12, 28))
        self.assertEqual(r["status"], "expired")

    def test_09_triage_card(self):
        actions = statute_graph.resolve_actions(["CO-96"], date(2026, 12, 1))
        card = triage_view.next_deadline_card(actions, font_scale=2.0)
        self.assertEqual(card["font_scale"], 2.0)
        self.assertIn("NSA", card["citation"] + card["headline"])

    def test_10_stdlib_purity(self):
        self.assertEqual(repro_check.check_purity(Path("wildcards")), [])

if __name__ == "__main__":
    unittest.main()
