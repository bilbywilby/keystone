import json
import unittest
from datetime import date
from pathlib import Path

from wildcards import (
    bundle_attest,
    bundle_chain,
    dispute_compiler,
    drift_sentinel,
    outbox,
    pii_guard,
    pricing_explain,
    repro_check,
    rule_pack_history,
    sol_clock_trap,
    statute_graph,
    triage_view,
)

class TestWildcards(unittest.TestCase):
    def test_01_statute_graph(self):
        info = statute_graph.explain_denial("CO-96", None)
        self.assertEqual(info["deadline_key"], "coverage_appeal_or_external_review")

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
        band = pricing_explain.variance_band(["150.00", "152.00", "155.00", "158.00", "160.00"])
        self.assertEqual(band["status"], "OK")
        self.assertEqual(band["count"], 5)

    def test_07_offline_outbox_conflict(self):
        ob = outbox.OfflineOutbox()
        self.assertTrue(ob.append("k1", {"v": 1}))
        self.assertFalse(ob.append("k1", {"v": 2}))
        self.assertEqual(len(ob.conflicts), 1)

    def test_08_drift_sentinel(self):
        r = drift_sentinel.evaluate_rule_pack("1.3", "2026-01-01", "2026-06-30", date(2026, 12, 28))
        self.assertEqual(r["status"], "expired")

    def test_09_triage_card(self):
        actions = [{"title": "EOB review", "due_date": "2026-12-01", "citation": "EOB/denial letter"}]
        card = triage_view.next_deadline_card(actions, font_scale=2.0)
        self.assertEqual(card["font_scale"], 2.0)
        self.assertIn("EOB review", card["headline"])

    def test_10_stdlib_purity(self):
        self.assertEqual(repro_check.check_purity(Path("wildcards")), [])

    def test_11_sol_clock_trap_pa_notice(self):
        r = sol_clock_trap.clock_anchor({"claim_id": "C1", "appeal_kind": "PA_MA", "notice_date": "2026-01-15"})
        self.assertEqual(r["clock"], "notice")
        self.assertEqual(r["anchor"], "2026-01-15")
        self.assertFalse(r["drift"])
        self.assertIsNone(r["reason"])

    def test_12_sol_clock_trap_medicare_presumed_receipt(self):
        r = sol_clock_trap.clock_anchor({"claim_id": "C2", "appeal_kind": "MEDICARE", "notice_date": "2026-01-15"})
        self.assertEqual(r["clock"], "receipt")
        self.assertEqual(r["anchor"], "2026-01-20")

    def test_13_sol_clock_trap_drift_flag(self):
        r = sol_clock_trap.clock_anchor({"claim_id": "C3", "appeal_kind": "MEDICARE", "notice_date": "2026-01-15", "receipt_date": "2026-01-25"})
        self.assertTrue(r["drift"])
        self.assertIn("10", r["reason"])

    def test_14_rule_pack_history_covers(self):
        packs = [
            {"schema_version": "1.0", "effective_date": "2026-01-01", "sunset_date": "2026-06-30"},
            {"schema_version": "2.0", "effective_date": "2026-07-01", "sunset_date": None},
        ]
        hit = rule_pack_history.covering_pack(date(2026, 3, 1), packs)
        self.assertEqual(hit["schema_version"], "1.0")
        hit2 = rule_pack_history.covering_pack(date(2026, 8, 1), packs)
        self.assertEqual(hit2["schema_version"], "2.0")
        self.assertFalse(rule_pack_history.temporal_blind(date(2026, 3, 1), packs))
        self.assertTrue(rule_pack_history.temporal_blind(date(2025, 1, 1), packs))

    def test_15_bundle_chain_roundtrip(self):
        entries = {"a.txt": "a" * 64, "b.txt": "b" * 64}
        receipt = bundle_chain.chain_manifest(entries, b"k")
        self.assertTrue(bundle_chain.verify_chain(receipt, b"k"))
        bad = dict(entries)
        bad["a.txt"] = "c" * 64
        receipt_bad = bundle_chain.chain_manifest(bad, b"k")
        self.assertNotEqual(receipt_bad["head"], receipt["head"])

    def test_16_pii_nested_redact(self):
        rec = {"claim": {"billing": {"note": "SSN 123-45-6789", "billed": "100.00"}}}
        clean, q = pii_guard.redact_record_nested(rec, b"salt")
        self.assertTrue(q)
        self.assertNotIn("123-45-6789", clean["claim"]["billing"]["note"])
        self.assertIn("[REDACTED:ssn:", clean["claim"]["billing"]["note"])

    def test_17_dispute_compiler_expand(self):
        meanings = {"CO-96": "Non-covered charge(s)."}
        out = dispute_compiler.expand_citations(["CO-96", "BOGUS-1"], meanings)
        self.assertEqual(out, ["Non-covered charge(s).", "BOGUS-1"])

    def test_18_pricing_cross_batch_drift(self):
        same = [["150.00", "152.00", "155.00"], ["150.00", "152.00", "155.00"]]
        res = pricing_explain.cross_batch_drift(same)
        self.assertFalse(res["drifted"])
        diff = [["150.00", "152.00", "155.00"], ["150.00", "152.00", "900.00"]]
        res2 = pricing_explain.cross_batch_drift(diff)
        self.assertTrue(res2["drifted"])
        mixed = pricing_explain.cross_batch_drift([[], ["150.00", "152.00", "155.00"]])
        self.assertIsNone(mixed["sets"][0])
        self.assertIsNotNone(mixed["sets"][1])

    def test_19_outbox_dead_letter(self):
        ob = outbox.OfflineOutbox()
        self.assertTrue(ob.append("k1", {"v": 1}))
        self.assertFalse(ob.append("k1", {"v": 2}))
        self.assertEqual(len(ob.dead_letters), 1)
        self.assertEqual(ob.dead_letters[0]["reason"], "CONFLICT")
        self.assertEqual(ob.dead_letters[0]["idempotency_key"], "k1")

    def test_20_statute_graph_ics_export(self):
        ics = statute_graph.to_ics("coverage_appeal_or_external_review", "2027-01-15")
        self.assertIn("BEGIN:VEVENT", ics)
        self.assertIn("DTSTART:20270115T000000Z", ics)
        self.assertIn("SUMMARY:coverage_appeal_or_external_review", ics)
        self.assertIn("\r\n", ics)
        self.assertNotIn("\\r", ics)

    def test_21_repro_check_dynamic_import(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "bad.py"
            bad.write_text("x = eval('1')\n", encoding="utf-8")
            v = repro_check.dynamic_import_violations(Path(td))
            self.assertEqual(v, [f"{bad.name}: dynamic call eval"])

    def test_22_triage_multi_signal(self):
        signals = [
            {"label": "Bundle ready", "priority": 3, "citation": "manifest ok", "detail": "bundle verified"},
            {"label": "Unknown: missing auth", "priority": 1, "citation": "auth missing", "detail": "N/A"},
        ]
        card = triage_view.priority_card(signals)
        self.assertIn("Bundle ready", card["headline"])
        self.assertEqual(card["signals"][0]["label"], "Bundle ready")

if __name__ == "__main__":
    unittest.main()
