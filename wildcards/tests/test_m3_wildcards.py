import unittest

from wildcards import (
    audit_dashboard,
    calm_mode,
    citation_sheet,
    cost_variance,
    deadline_copilot,
    dispute_packet_builder,
    evidence_integrity,
    pattern_ledger,
    pii_redaction_studio,
    timeline_rail,
)


class TestM3Wildcards(unittest.TestCase):
    def test_timeline_rail_builds_sorted_events_and_missing(self):
        out = timeline_rail.build_timeline({
            "claim_id": "C1",
            "service_date": "2026-01-10",
            "denial_date": "2026-02-01",
            "eob_date": "2026-01-20",
        })
        self.assertEqual(out["claim_id"], "C1")
        self.assertEqual([e["type"] for e in out["events"]], ["service", "eob", "denial"])
        self.assertIn("bill_issued_date", out["missing_fields"])

    def test_timeline_deadline_status(self):
        self.assertEqual(timeline_rail.deadline_status("2026-03-01", "2026-03-15")["status"], "time_barred")
        self.assertEqual(timeline_rail.deadline_status("2026-03-20", "2026-03-01")["status"], "urgent")
        self.assertEqual(timeline_rail.deadline_status("2026-05-01", "2026-03-01")["status"], "on_track")

    def test_audit_dashboard_summary(self):
        out = audit_dashboard.summarize_findings([
            {"id": "f2", "statute": "NSA_OON_EMERGENCY", "severity": "high", "template_id": "B-1", "evidence": ["a"]},
            {"id": "f1", "statute": "PA_SOL_4Y", "severity": "medium", "template_id": "A-1", "evidence": []},
        ], claim_id_hash="h123")
        self.assertEqual(out["total_flags"], 2)
        self.assertEqual(out["high_severity"], 1)
        self.assertEqual(out["next_action"]["finding_id"], "f2")

    def test_pii_redaction_studio_report(self):
        out = pii_redaction_studio.build_redaction_report(
            {"patient_name": "Jane Doe", "ssn": "123-45-6789", "note": "call 555-123-4567"},
            b"salt",
        )
        rec = out["redacted_record"]
        self.assertNotEqual(rec["patient_name"], "Jane Doe")
        self.assertNotIn("123-45-6789", str(rec["ssn"]))
        self.assertNotIn("555-123-4567", rec["note"])
        self.assertGreaterEqual(out["fields_found"], 2)

    def test_citation_sheet_known_and_fallback(self):
        known = citation_sheet.build_citation({"rule_id": "PA_SOL_4Y"}, rules_version="2026.1")
        self.assertEqual(known["template_id"], "A-1")
        self.assertEqual(known["version"], "2026.1")
        unknown = citation_sheet.build_citation({"rule_id": "X_NEW"}, rules_version="2026.1")
        self.assertEqual(unknown["metadata_status"], "missing_metadata")

    def test_dispute_packet_builder_deterministic(self):
        req = dispute_packet_builder.build_packet_request("h1", "A-1", ["f2", "f1"], ["e1"], "note")
        a = dispute_packet_builder.packet_result(req, "body")
        b = dispute_packet_builder.packet_result(req, "body")
        self.assertEqual(a, b)
        self.assertEqual(a["bytes"], 4)

    def test_cost_variance_integrity(self):
        out = cost_variance.analyze_amounts(10000, 8000, 2000, expected_allowed_cents=7000)
        self.assertTrue(out["integrity_ok"])
        self.assertEqual(out["variance"]["delta_cents"], 1000)
        bad = cost_variance.analyze_amounts(10000, 2000, 3000)
        self.assertFalse(bad["integrity_ok"])
        self.assertIn("paid_exceeds_allowed", bad["errors"])

    def test_pattern_ledger_aggregates(self):
        out = pattern_ledger.aggregate_patterns([
            {"entity_hash": "e1", "role": "provider", "claim_id_hash": "c1", "statutes": ["NSA_OON_EMERGENCY"], "severity": "high"},
            {"entity_hash": "e1", "role": "provider", "claim_id_hash": "c2", "statutes": ["NSA_OON_EMERGENCY"], "severity": "medium"},
            {"entity_hash": "e2", "role": "insurer", "claim_id_hash": "c1", "statutes": ["PA_SOL_4Y"], "severity": "low"},
        ])
        self.assertEqual(out["entity_count"], 2)
        self.assertEqual(out["entities"][0]["entity_hash"], "e1")
        self.assertEqual(out["entities"][0]["claim_count"], 2)

    def test_evidence_vault_chain(self):
        a1 = evidence_integrity.artifact_status("a.txt", b"hello")
        a2 = evidence_integrity.artifact_status("b.txt", b"world", previous_hash=a1["chain_hash"])
        self.assertEqual(evidence_integrity.verify_chain([a1, a2])["ok"], True)
        bad = dict(a2)
        bad["sha256"] = "0" * 64
        self.assertFalse(evidence_integrity.verify_chain([a1, bad])["ok"])

    def test_deadline_copilot(self):
        out = deadline_copilot.build_tasks("h1", "2026-03-01", {"sol_due": "2026-03-10", "appeal_due": "2026-02-20"})
        self.assertEqual(out["overall_status"], "overdue")
        self.assertEqual(out["tasks"][0]["status"], "overdue")
        self.assertEqual(out["tasks"][1]["status"], "due_soon")

    def test_calm_mode_normalizes(self):
        p = calm_mode.normalize_prefs({"text_scale": 9, "high_contrast": 1, "reduce_motion": True})
        self.assertEqual(p["text_scale"], 2.0)
        self.assertTrue(p["high_contrast"])
        rendered = calm_mode.render_summary({"plain_summary": "Hi", "legal_detail": "Law"}, p)
        self.assertIn("Hi", rendered["text"])


if __name__ == "__main__":
    unittest.main()
