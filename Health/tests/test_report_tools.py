# ==============================================================================
# Health/tests/test_report_tools.py
# Smoke tests for report/validator utilities (stdlib-only)
# ==============================================================================

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.report_common import load_json_payloads, money
from src.validate_audit_json import validate_payload


class TestReportTools(unittest.TestCase):
    def test_money_formats_cents(self) -> None:
        self.assertEqual(money(12345), "$123.45")
        self.assertEqual(money(0), "$0.00")
        self.assertEqual(money(True), "unknown")

    def test_load_json_payloads_rejects_duplicate_keys(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "dup.json"
            p.write_text('{"a":1,"a":2}', encoding="utf-8")
            with self.assertRaises(ValueError):
                load_json_payloads(p)

    def test_load_json_payloads_rejects_bom(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bom.json"
            p.write_bytes(b"\xef\xbb\xbf" + b'{"a":1}')
            with self.assertRaises(ValueError):
                load_json_payloads(p)

    def test_validate_payload_accepts_audit_shape(self) -> None:
        payload = {
            "schema_version": "1.0.0",
            "metadata": {"record_id": "X"},
            "claim_summary": {"billed_cents": 100, "allowed_cents": 80, "paid_cents": 60, "patient_resp_cents": 20, "disputed_delta_cents": 0},
            "chronology": [],
            "findings": [],
        }
        self.assertEqual(validate_payload(payload), [])


if __name__ == "__main__":
    unittest.main()
