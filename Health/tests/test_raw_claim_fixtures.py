# ==============================================================================
# Health/tests/test_raw_claim_fixtures.py
# Raw claim input fixture validation (stdlib-only)
# ==============================================================================

from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "Health" / "fixtures" / "claim_fixtures.json"
SCHEMA = ROOT / "Health" / "src" / "raw_claim_input.schema.json"


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def validate_raw_claim(value: object) -> list[str]:
    errors: list[str] = []
    if not isinstance(value, list) or not value:
        return ["root must be a non-empty array"]
    required = {"record_id", "policy_id", "service_date", "billed_amount", "allowed_amount", "paid_amount", "denial_reason", "rules_version", "audit_run_id"}
    for i, item in enumerate(value):
        p = f"root[{i}]"
        if not isinstance(item, dict):
            errors.append(f"{p}: must be object")
            continue
        missing = sorted(required - set(item.keys()))
        extra = sorted(set(item.keys()) - required)
        if missing:
            errors.append(f"{p}: missing keys {missing}")
        if extra:
            errors.append(f"{p}: unexpected keys {extra}")
        for k in ("record_id", "policy_id", "service_date", "rules_version", "audit_run_id"):
            if k in item and (not isinstance(item[k], str) or not item[k].strip()):
                errors.append(f"{p}.{k}: must be non-empty string")
        sd = item.get("service_date")
        if isinstance(sd, str) and (len(sd) != 10 or sd[4] != "-" or sd[7] != "-"):
            errors.append(f"{p}.service_date: must be YYYY-MM-DD")
        for k in ("billed_amount", "allowed_amount", "paid_amount"):
            if k in item and (not _is_int(item[k]) or item[k] < 0):
                errors.append(f"{p}.{k}: must be integer cents >= 0")
        if "denial_reason" in item and not (isinstance(item["denial_reason"], str) or item["denial_reason"] is None):
            errors.append(f"{p}.denial_reason: must be string or null")
    return errors


class TestRawClaimFixtures(unittest.TestCase):
    def test_raw_claim_fixture_validates(self) -> None:
        self.assertTrue(SCHEMA.exists(), f"missing schema: {SCHEMA}")
        self.assertTrue(FIXTURE.exists(), f"missing fixture: {FIXTURE}")
        raw = FIXTURE.read_text(encoding="utf-8")
        self.assertFalse(raw.startswith("\ufeff"))
        data = json.loads(raw)
        errors = validate_raw_claim(data)
        self.assertEqual(errors, [])

    def test_schema_is_valid_json_object(self) -> None:
        schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
        self.assertEqual(schema.get("type"), "array")


if __name__ == "__main__":
    unittest.main()

class TestRawClaimFixtureBoundaries(unittest.TestCase):
    def test_rejects_float_and_bool_cents(self) -> None:
        bad = [{
            "record_id": "X", "policy_id": "P", "service_date": "2025-01-01",
            "billed_amount": 100.0, "allowed_amount": 80, "paid_amount": 60,
            "denial_reason": None, "rules_version": "1", "audit_run_id": "A"
        }]
        self.assertTrue(validate_raw_claim(bad))
        bad2 = list(bad)
        bad2[0] = dict(bad[0], billed_amount=True)
        self.assertTrue(validate_raw_claim(bad2))

    def test_rejects_negative_and_wrong_types(self) -> None:
        base = {
            "record_id": "X", "policy_id": "P", "service_date": "2025-01-01",
            "billed_amount": 100, "allowed_amount": 80, "paid_amount": 60,
            "denial_reason": "other", "rules_version": "1", "audit_run_id": "A"
        }
        self.assertTrue(validate_raw_claim([dict(base, paid_amount=-1)]))
        self.assertTrue(validate_raw_claim([dict(base, service_date="01-01-2025")]))
        self.assertTrue(validate_raw_claim([dict(base, record_id="")]))

    def test_rejects_unexpected_keys(self) -> None:
        base = {
            "record_id": "X", "policy_id": "P", "service_date": "2025-01-01",
            "billed_amount": 100, "allowed_amount": 80, "paid_amount": 60,
            "denial_reason": None, "rules_version": "1", "audit_run_id": "A",
            "extra": "nope"
        }
        self.assertTrue(validate_raw_claim([base]))
