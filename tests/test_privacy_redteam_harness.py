import io
import json
import logging
import unittest
from pathlib import Path

from Health.src.intake_redact import redact_payload
from Health.src.schema import ClaimRecord, PII_FIELDS, is_sanitized_token, sanitize_pii


# Synthetic PII fixtures (NOT real people). These must never appear in outputs.
SYNTHETIC_PII = {
    "ssn": "123-45-6789",
    "dob": "1942-07-04",
    "mrn": "MRN-00012345",
    "member_id": "MEM-998877",
    "patient_name": "Jane Q Example",
    "street_address": "123 Example Street Apt 4",
    "city": "Harrisburg",
    "state": "PA",
    "zip_code": "17101",
    "phone": "717-555-0100",
    "email": "jane.example@example.test",
    "policy_number": "POL-ABC-12345",
    "group_number": "GRP-77777",
    "employer_id": "EMP-4321",
    "plan_id": "PLAN-GOLD-01",
    "subscriber_id": "SUB-00001",
}

RAW_VALUES = [v for v in SYNTHETIC_PII.values() if v]


def _assert_no_raw_pii(text: str, *, label: str) -> None:
    for raw in RAW_VALUES:
        assert raw not in text, f"raw PII leaked in {label}: {raw!r}"
        # also check common partials that should not survive
    # SSN fragments
    assert "123-45-6789" not in text
    assert "00012345" not in text
    assert "Jane Q Example" not in text
    assert "jane.example@example.test" not in text
    assert "717-555-0100" not in text


class PrivacyRedTeamHarnessTests(unittest.TestCase):
    def test_sanitize_pii_returns_token_and_is_deterministic(self) -> None:
        token1 = sanitize_pii(SYNTHETIC_PII["ssn"], "ssn", salt="test-salt")
        token2 = sanitize_pii(SYNTHETIC_PII["ssn"], "ssn", salt="test-salt")
        token3 = sanitize_pii(SYNTHETIC_PII["ssn"], "ssn", salt="different-salt")
        self.assertEqual(token1, token2)
        self.assertNotEqual(token1, token3)
        self.assertTrue(is_sanitized_token(token1))
        self.assertNotIn(SYNTHETIC_PII["ssn"], token1)

    def test_same_value_different_field_produces_different_token(self) -> None:
        same = "SAME-VALUE-123"
        a = sanitize_pii(same, "member_id", salt="s")
        b = sanitize_pii(same, "policy_number", salt="s")
        self.assertNotEqual(a, b)
        self.assertTrue(is_sanitized_token(a))
        self.assertTrue(is_sanitized_token(b))

    def test_claim_record_export_contains_no_raw_pii(self) -> None:
        record = ClaimRecord.from_raw_json(
            {
                "record_id": "RT-001",
                "policy_id": "POL-001",
                "service_date": "2025-01-15",
                "billed_amount": 1000.0,
                "allowed_amount": 800.0,
                "paid_amount": 600.0,
                "denial_reason": "",
                "rules_version": "test-v1",
                "audit_run_id": "audit-rt-1",
                **SYNTHETIC_PII,
            },
            salt="redteam-salt",
        )

        d = record.to_dict()
        j = record.to_json()
        r = repr(record)
        s = str(record.__dict__)

        for label, text in [("dict", json.dumps(d)), ("json", j), ("repr", r), ("dict_str", s)]:
            _assert_no_raw_pii(text, label=label)

        # Tokens should be present where values were provided
        self.assertTrue(is_sanitized_token(d["ssn_token"]))
        self.assertTrue(is_sanitized_token(d["member_id_token"]))
        self.assertTrue(is_sanitized_token(d["patient_name_token"]))

        # Raw private attrs must be None after sanitize
        for name in vars(record):
            if name.startswith("_raw_"):
                self.assertIsNone(getattr(record, name), name)

    def test_redact_payload_drops_blocked_keys(self) -> None:
        payload = {
            "claim_code": "CO-16",
            "member_id": SYNTHETIC_PII["member_id"],
            "patient_name": SYNTHETIC_PII["patient_name"],
            "ssn": SYNTHETIC_PII["ssn"],
            "dob": SYNTHETIC_PII["dob"],
            "address": SYNTHETIC_PII["street_address"],
            "phone": SYNTHETIC_PII["phone"],
            "mrn": SYNTHETIC_PII["mrn"],
            "email": SYNTHETIC_PII["email"],
            "allowed_cents": 12500,
            "service_date": "2025-01-15",
        }
        clean, dropped = redact_payload(payload)
        clean_json = json.dumps(clean, sort_keys=True)
        _assert_no_raw_pii(clean_json, label="redacted_payload")
        self.assertIn("claim_code", clean)
        self.assertIn("allowed_cents", clean)
        self.assertNotIn("member_id", clean)
        self.assertNotIn("ssn", clean)
        self.assertNotIn("patient_name", clean)
        self.assertTrue(len(dropped) >= 7)

    def test_logging_output_does_not_leak_raw_pii(self) -> None:
        record = ClaimRecord.from_raw_json(
            {
                "record_id": "RT-LOG-001",
                "policy_id": "POL-LOG",
                "service_date": "2025-02-01",
                "billed_amount": 100.0,
                "allowed_amount": 80.0,
                "paid_amount": 60.0,
                "denial_reason": "",
                "rules_version": "test-v1",
                "audit_run_id": "audit-log",
                **SYNTHETIC_PII,
            },
            salt="log-salt",
        )

        stream = io.StringIO()
        handler = logging.StreamHandler(stream)
        logger = logging.getLogger("privacy-redteam-test")
        logger.handlers[:] = [handler]
        logger.setLevel(logging.INFO)
        logger.propagate = False

        # Simulate common logging mistakes safely: only log sanitized export.
        logger.info("claim=%s", record.to_json())
        logger.info("claim_dict=%s", record.to_dict())

        out = stream.getvalue()
        _assert_no_raw_pii(out, label="logs")

    def test_known_pii_field_names_are_covered(self) -> None:
        # Guardrail: expected high-risk fields are in the schema's PII_FIELDS.
        for field in ["ssn", "dob", "mrn", "member_id", "patient_name", "street_address", "phone", "email", "policy_number"]:
            self.assertIn(field, PII_FIELDS)


if __name__ == "__main__":
    unittest.main()
