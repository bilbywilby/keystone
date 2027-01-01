import unittest
from decimal import Decimal

from wildcards.durable_outbox import DurableJsonlOutbox, OutboxConflictError
from wildcards.hmac_scrub import pseudonymize_identifier, suppress_small_cohorts
from wildcards.pii_guard import redact_identifier, redact_record, redact_value
from wildcards import pii_redaction_studio, pricing_explain
from wildcards.statute_graph import explain_denial, resolve_deadline, to_ics, to_ics_events


class StatuteGraphBoundaryTests(unittest.TestCase):
    def test_normalizes_ascii_and_unicode_hyphens(self):
        self.assertEqual(resolve_deadline("CO-45", None), "contract_rate_review")
        self.assertEqual(resolve_deadline("CO\u201145", None), "contract_rate_review")
        out = explain_denial("co-197", None)
        self.assertEqual(out["carc"], "CO\u2011197")
        self.assertEqual(out["deadline_key"], "prior_auth_appeal")

    def test_unknown_codes_are_non_authoritative_and_review_required(self):
        out = explain_denial("ZZ-999", "R-999")
        self.assertIsNone(out["deadline_key"])
        self.assertFalse(out["known_carc"])
        self.assertFalse(out["known_rarc"])
        self.assertTrue(out["review_required"])
        self.assertTrue(out["not_authoritative"])

    def test_conflict_notes_preserved_for_carc_and_rarc(self):
        out = explain_denial("CO-16", "N130")
        self.assertEqual(out["deadline_key"], "appeal_internal")
        self.assertTrue(any("prioritize CARC" in c for c in out["conflicts"]))
        self.assertTrue(out["evidence_checklist"])

    def test_ics_is_deterministic_for_same_input(self):
        a = to_ics("appeal_internal", "2026-03-01")
        b = to_ics("appeal_internal", "2026-03-01")
        self.assertEqual(a, b)
        self.assertIn("BEGIN:VEVENT", a)
        self.assertIn("SUMMARY:appeal_internal", a)
        multi = to_ics_events([("appeal_internal", "2026-03-01"), ("timely_filing_review", "2026-04-01")])
        self.assertEqual(multi.count("BEGIN:VEVENT"), 2)


class PiiRedactionBoundaryTests(unittest.TestCase):
    def test_pseudonymize_identifier_requires_non_empty_salt(self):
        with self.assertRaises(ValueError):
            redact_identifier("123-45-6789", b"")
        with self.assertRaises(ValueError):
            pseudonymize_identifier("123-45-6789", "")

    def test_pseudonymize_identifier_is_deterministic_and_salt_isolated(self):
        a = redact_identifier(" 123-45-6789 ", b"salt-a")
        b = redact_identifier("123-45-6789", b"salt-a")
        c = redact_identifier("123-45-6789", b"salt-b")
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)
        self.assertEqual(redact_identifier("   ", b"salt-a"), "")

    def test_redaction_handles_unicode_text_without_losing_non_pii(self):
        record = {
            "patient_name": "Zoë François",
            "note": "Email zoe@example.com about café visit 555-123-4567",
            "ssn": "123-45-6789",
        }
        clean, quarantined = redact_record(record, b"salt")
        self.assertTrue(quarantined)
        self.assertNotIn("zoe@example.com", str(clean["note"]))
        self.assertNotIn("555-123-4567", str(clean["note"]))
        self.assertIn("café visit", str(clean["note"]))
        self.assertNotEqual(clean["patient_name"], "Zoë François")
        self.assertNotIn("123-45-6789", str(clean["ssn"]))

    def test_redact_value_recurses_nested_structures(self):
        payload = {"items": [{"email": "a@b.com", "ok": "hello"}, "555-222-3333"]}
        clean, quarantined = redact_value(payload, b"salt")
        self.assertTrue(quarantined)
        self.assertNotIn("a@b.com", str(clean))
        self.assertNotIn("555-222-3333", str(clean))
        self.assertIn("hello", str(clean))

    def test_redaction_report_flags_pii(self):
        out = pii_redaction_studio.build_redaction_report({"note": "SSN 123-45-6789"}, b"salt")
        self.assertGreaterEqual(out["fields_found"], 1)
        self.assertNotIn("123-45-6789", str(out["redacted_record"]["note"]))

    def test_small_cohort_suppression_is_fail_closed_on_bad_k(self):
        with self.assertRaises(ValueError):
            suppress_small_cohorts([{"zip": "19103"}], "zip", k_min=1)
        out = suppress_small_cohorts(
            [{"zip": "19103"}, {"zip": "19103"}, {"zip": "99999"}],
            "zip",
            k_min=2,
        )
        self.assertEqual(out["kept_count"], 2)
        self.assertEqual(out["suppressed_count"], 1)


class PricingExplainBoundaryTests(unittest.TestCase):
    def test_round_half_up_boundaries(self):
        self.assertEqual(pricing_explain.round_half_up("1.005", 2), Decimal("1.01"))
        self.assertEqual(pricing_explain.round_half_up("1.004", 2), Decimal("1.00"))

    def test_rejects_non_finite_and_invalid_values(self):
        with self.assertRaises(ValueError):
            pricing_explain.round_half_up(float("nan"))
        with self.assertRaises(ValueError):
            pricing_explain.round_half_up(float("inf"))
        with self.assertRaises(ValueError):
            pricing_explain.mad_iqr_p95(["nope"])

    def test_variance_band_marks_small_and_negative_samples(self):
        out = pricing_explain.variance_band([Decimal("-1.00"), Decimal("2.00")])
        self.assertEqual(out["status"], "OK")
        self.assertIn("small_sample_lt_3", out["warnings"])
        self.assertIn("negative_values_present", out["warnings"])
        self.assertEqual(out["count"], 2)

    def test_cross_batch_drift_is_deterministic(self):
        a = pricing_explain.cross_batch_drift([[10.0, 20.0, 30.0], [10.0, 20.0, 30.0]])
        b = pricing_explain.cross_batch_drift([[10.0, 20.0, 30.0], [10.0, 20.0, 30.0]])
        self.assertEqual(a, b)
        self.assertFalse(a["drifted"])
        drifted = pricing_explain.cross_batch_drift([[10.0, 20.0, 30.0], [10.0, 20.0, 99.0]])
        self.assertTrue(drifted["drifted"])

    def test_provenance_label_never_claims_verified_without_all_inputs(self):
        self.assertEqual(pricing_explain.provenance_label(True, True, True), "VERIFIED")
        self.assertEqual(pricing_explain.provenance_label(False, True, True), "MISSING_LOCALITY")
        self.assertEqual(pricing_explain.provenance_label(True, False, True), "UNVERIFIED_CONTRACT_TERM")


class DurableOutboxBoundaryTests(unittest.TestCase):
    def test_duplicate_ack_is_idempotent(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as td:
            box = DurableJsonlOutbox(Path(td))
            box.enqueue("k1", {"v": 1})
            first = box.ack("k1")
            second = box.ack("k1")
            self.assertEqual(first["state"], "ACKED")
            self.assertEqual(second["state"], "ACKED")
            self.assertEqual(second["idempotency_key"], "k1")

    def test_idempotency_conflict_quarantines_payload(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as td:
            box = DurableJsonlOutbox(Path(td))
            box.enqueue("k1", {"v": 1})
            with self.assertRaises(OutboxConflictError):
                box.enqueue("k1", {"v": 2})
            self.assertEqual(list(box.pending_keys()), ["k1"])


if __name__ == "__main__":
    unittest.main()
