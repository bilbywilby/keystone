"""Unit tests for CO-16 denial and Medicare COB secondary fixture invariants (Keystone schema)."""

from __future__ import annotations

import json
import unittest
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "Health" / "fixtures"


def _load(name: str) -> list[dict[str, Any]]:
    path = FIXTURES / name
    raw = path.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf"), "UTF-8 BOM forbidden"
    data = json.loads(raw.decode("utf-8"))
    assert isinstance(data, list) and data
    return data


def _assert_no_float(obj: Any, path: str = "$") -> None:
    if isinstance(obj, float):
        raise AssertionError(f"float forbidden at {path}")
    if isinstance(obj, dict):
        for k, v in obj.items():
            _assert_no_float(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _assert_no_float(v, f"{path}[{i}]")


class TestCo16AndCobFixtures(unittest.TestCase):
    def test_missing_info_denial_co16_invariants(self) -> None:
        records = _load("claim_fixtures_missing_info_denial.json")
        _assert_no_float(records)
        r = records[0]
        self.assertEqual(r["record_id"], "EXP-2023-001-MI")
        cs = r["claim_summary"]
        for k in ("billed_cents", "allowed_cents", "paid_cents", "patient_resp_cents", "disputed_delta_cents"):
            v = cs[k]
            self.assertIsInstance(v, int)
            self.assertNotIsInstance(v, bool)
            self.assertGreaterEqual(v, 0)
        self.assertEqual(cs["allowed_cents"], 0)
        self.assertEqual(cs["paid_cents"], 0)
        self.assertEqual(cs["patient_resp_cents"], 0)
        self.assertEqual(cs["disputed_delta_cents"], cs["billed_cents"])
        findings = r["findings"]
        self.assertTrue(findings)
        f = findings[0]
        self.assertEqual(f["denial_integrity_status"], "PASS")
        self.assertIn("CO-16", f["summary"])
        self.assertEqual(f["observed_cents"], cs["billed_cents"])
        self.assertEqual(f["variance_cents"], cs["billed_cents"])

    def test_medicare_cob_secondary_reconciled_invariants(self) -> None:
        records = _load("claim_fixtures_medicare_cob_secondary.json")
        _assert_no_float(records)
        r = records[0]
        self.assertEqual(r["record_id"], "EXP-2023-001-COBSEC")
        self.assertEqual(r["metadata"]["plan_type"], "MEDICARE")
        cs = r["claim_summary"]
        for k in ("billed_cents", "allowed_cents", "paid_cents", "qpa_or_fmv_cents", "patient_resp_cents", "disputed_delta_cents"):
            v = cs[k]
            self.assertIsInstance(v, int)
            self.assertNotIsInstance(v, bool)
            self.assertGreaterEqual(v, 0)
        self.assertLessEqual(cs["paid_cents"], cs["allowed_cents"])
        self.assertLessEqual(cs["patient_resp_cents"], cs["allowed_cents"])
        self.assertEqual(cs["disputed_delta_cents"], 0)
        # reconciled coordination: allowed/paid/patient_resp are internally consistent for this fixture
        self.assertEqual(cs["allowed_cents"], 85000)
        self.assertEqual(cs["paid_cents"], 80000)
        self.assertEqual(cs["patient_resp_cents"], 5000)
        self.assertEqual(r["findings"], [])
        # chronology includes primary and secondary adjudication events
        event_types = [e["event_type"] for e in r["chronology"]]
        self.assertIn("PRIMARY_ADJUDICATION", event_types)
        self.assertIn("SECONDARY_ADJUDICATION", event_types)

    def test_manifest_entries_present_and_sorted(self) -> None:
        manifest = json.loads((FIXTURES / "fixtures_manifest.json").read_text(encoding="utf-8"))
        entries = manifest.get("entries") or manifest.get("fixtures") or []
        files = [e.get("file") for e in entries if isinstance(e, dict)]
        self.assertEqual(files, sorted(files))
        by = {e["file"]: e for e in entries if isinstance(e, dict) and "file" in e}
        for name, family in [
            ("claim_fixtures_missing_info_denial.json", "missing_info_denial"),
            ("claim_fixtures_medicare_cob_secondary.json", "medicare_cob_secondary"),
        ]:
            self.assertIn(name, by)
            self.assertEqual(by[name]["fixture_family"], family)
            self.assertTrue(isinstance(by[name].get("sha256_raw_utf8"), str) and len(by[name]["sha256_raw_utf8"]) == 64)


if __name__ == "__main__":
    unittest.main()
