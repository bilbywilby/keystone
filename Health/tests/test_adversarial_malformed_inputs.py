"""Adversarial/malformed input tests (stdlib-only, fail-closed)."""

import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load_schema_test():
    spec = importlib.util.spec_from_file_location("test_claim_fixtures_schema", ROOT / "Health/tests/test_claim_fixtures_schema.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestAdversarialMalformedInputs(unittest.TestCase):
    def test_schema_rejects_float_nan_inf_like_and_bad_types(self):
        m = load_schema_test()
        base = {
            "schema_version": "1.0.0", "record_id": "EXP-2023-001-X",
            "metadata": {"record_id": "EXP-2023-001-X"},
            "claim_summary": {"dos_start":"2025-01-01","dos_end":"2025-01-01","billed_cents":1000,"allowed_cents":800,"paid_cents":600,"patient_resp_cents":200,"disputed_delta_cents":0},
            "chronology": [], "findings": [],
        }
        bads = [
            {**base, "claim_summary": {**base["claim_summary"], "billed_cents": -1}},
            {**base, "claim_summary": {**base["claim_summary"], "billed_cents": 1.0}},
            {**base, "claim_summary": {**base["claim_summary"], "billed_cents": True}},
            {**base, "claim_summary": {**base["claim_summary"], "billed_cents": "1000"}},
        ]
        for payload in bads:
            with self.subTest(payload=payload["claim_summary"]["billed_cents"]):
                errs = m.validate_audit_payload(payload)
                self.assertTrue(errs)

    def test_schema_rejects_missing_required_top_level(self):
        m = load_schema_test()
        errs = m.validate_audit_payload({"schema_version": "1.0.0"})
        self.assertTrue(errs)


if __name__ == "__main__":
    unittest.main()
