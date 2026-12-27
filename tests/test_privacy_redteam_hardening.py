import json
import unittest

from Health.src.intake_redact import redact_payload
from Health.src.schema import ClaimRecord, is_sanitized_token, sanitize_pii


class PrivacyRedTeamHardeningTests(unittest.TestCase):
    def test_unicode_and_zero_width_identifiers_do_not_leak(self) -> None:
        tricky_name = "J\u200bane\ufeff Q\u00a0Example"  # zero-width + NBSP
        tricky_member = "MEM\u200d-998877"
        record = ClaimRecord.from_raw_json(
            {
                "record_id": "RT-U1",
                "policy_id": "POL-U1",
                "service_date": "2025-01-15",
                "billed_amount": 1000,
                "allowed_amount": 800,
                "paid_amount": 600,
                "patient_name": tricky_name,
                "member_id": tricky_member,
                "ssn": "123-45-6789",
            },
            salt="unicode-salt",
        )
        out = record.to_json()
        self.assertNotIn(tricky_name, out)
        self.assertNotIn(tricky_member, out)
        self.assertNotIn("123-45-6789", out)
        self.assertTrue(is_sanitized_token(record.to_dict()["patient_name_token"]))
        self.assertTrue(is_sanitized_token(record.to_dict()["member_id_token"]))

    def test_nested_list_of_dict_payload_redaction(self) -> None:
        payload = {
            "claim_code": "CO-16",
            "items": [
                {"line": 1, "member_id": "MEM-1", "amount_cents": 100},
                {"line": 2, "patient_name": "Jane Q Example", "amount_cents": 200},
            ],
            "meta": {"contact": {"email": "jane.example@example.test", "ok": True}},
        }
        clean, blocked = redact_payload(payload)
        text = json.dumps(clean, sort_keys=True)
        self.assertNotIn("MEM-1", text)
        self.assertNotIn("Jane Q Example", text)
        self.assertNotIn("jane.example@example.test", text)
        self.assertIn("amount_cents", text)
        self.assertIn("ok", text)
        # dotted paths show nested blocking
        self.assertTrue(any("member_id" in b for b in blocked))
        self.assertTrue(any("patient_name" in b for b in blocked))
        self.assertTrue(any("email" in b for b in blocked))

    def test_salt_rotation_isolation(self) -> None:
        value = "123-45-6789"
        a1 = sanitize_pii(value, "ssn", salt="salt-A")
        a2 = sanitize_pii(value, "ssn", salt="salt-A")
        b1 = sanitize_pii(value, "ssn", salt="salt-B")
        self.assertEqual(a1, a2)
        self.assertNotEqual(a1, b1)
        self.assertTrue(is_sanitized_token(a1))
        self.assertTrue(is_sanitized_token(b1))

        record_a = ClaimRecord.from_raw_json(
            {"record_id": "R1", "policy_id": "P1", "service_date": "2025-01-01",
             "billed_amount": 1, "allowed_amount": 1, "paid_amount": 1, "ssn": value},
            salt="salt-A",
        )
        record_b = ClaimRecord.from_raw_json(
            {"record_id": "R1", "policy_id": "P1", "service_date": "2025-01-01",
             "billed_amount": 1, "allowed_amount": 1, "paid_amount": 1, "ssn": value},
            salt="salt-B",
        )
        self.assertNotEqual(record_a.to_dict()["ssn_token"], record_b.to_dict()["ssn_token"])


if __name__ == "__main__":
    unittest.main()
