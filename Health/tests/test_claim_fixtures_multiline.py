# ==============================================================================
# Health/tests/test_claim_fixtures_multiline.py
# Unit tests for multi-line PA claim fixtures (conservation, NCCI PTP, COB Loop 2430)
# ==============================================================================
#
# Purpose:
#   Asserts conservation, NCCI PTP bundling, and COB Loop 2430 residual math
#   for multi-line claim fixtures. Validates schema compliance, billed cents
#   conservation, NCCI PTP bundle detection (suppressible by distinct-site
#   modifiers), and COB Loop 2430 residual mathematics.
#
# Fixtures Tested (Health/fixtures/claim_fixtures_multiline.json):
#   - F-SPLIT-2026-001 (F-EXP-2023-001-ML): Split modifiers (-26/-TC) plus
#     duplicate global 74177 line. Billed conservation: 45000+95000+35000+20000=195000.
#   - F-BND-2026-014 (F-NSA-2023-017-ML): NCCI PTP Column 2 edit (29877 bundled
#     into 29881), J3301 units: 2, zero-payment denial → FAIL_PA_ZERO_PAYMENT.
#   - F-COB-2026-088 (F-501R-2023-042-ML): COB secondary loop; billed 86000,
#     allowed 54000, paid 43200; cob_loop_2430: SVD 43200, CO-45 32000, PR-2 10800.
#
# Test Functions:
#   test_schema_and_billed_cents_conservation_across_all_fixtures:
#     Validates schema + conservation for all 3 records; detects drift.
#   test_ncci_ptp_bundling_detection_and_modifier_bypass:
#     Detects NCCI PTP bundles; verifies XU/59 modifier bypass.
#   test_cob_loop_2430_residual_math:
#     Computes residual PR-2 exposure under candidate CO-45 adjustments.
#
# Usage:
#   python -m unittest tests.test_claim_fixtures_multiline -v
#   # or from test file directly:
#   from tests.test_claim_fixtures_multiline import TestClaimFixturesMultiline
#   unittest.main()
#
# Dependencies:
#   - tests/test_claim_fixtures_disk.py (load_fixture_bytes_guarded)
#   - tests/test_claim_fixtures_schema.py (validate_audit_payload)
#
# ==============================================================================

"""Unit tests for multi-line PA claim fixtures (conservation, NCCI PTP, COB Loop 2430)."""

from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path
from typing import Any

try:
    from tests.test_claim_fixtures_disk import load_fixture_bytes_guarded
    from tests.test_claim_fixtures_schema import validate_audit_payload
except ModuleNotFoundError:
    from Health.tests.test_claim_fixtures_disk import load_fixture_bytes_guarded
    from Health.tests.test_claim_fixtures_schema import validate_audit_payload

MULTILINE_FIXTURES_REL_PATH = Path("Health/fixtures/claim_fixtures_multiline.json")

# Minimal NCCI PTP Column 1 -> Column 2 pairs for fixture verification.
NCCI_PTP_BUNDLES: dict[str, set[str]] = {
    "29881": {"29877"},
}
DISTINCT_SITE_MODIFIERS = {"59", "XE", "XP", "XS", "XU"}


def assert_line_item_billed_conservation(record: dict[str, Any]) -> None:
    """Assert sum(line_items[*].billed_cents) == claim_summary.billed_cents."""
    summary = record["claim_summary"]
    expected_total = summary["billed_cents"]
    findings = record.get("findings", [])
    if not findings:
        raise AssertionError(f"Record {record['metadata']['claim_fingerprint_sha256']} has no findings")

    line_items = findings[0].get("line_items", [])
    if not line_items:
        raise AssertionError(f"Finding {findings[0]['finding_id']} has no line_items")

    actual_total = sum(item["billed_cents"] for item in line_items)
    if actual_total != expected_total:
        raise AssertionError(
            f"billed_cents conservation mismatch for {findings[0]['finding_id']}: "
            f"sum(line_items)={actual_total} != claim_summary.billed_cents={expected_total}"
        )


def detect_ncci_ptp_bundles(
    line_items: list[dict[str, Any]],
    ptp_table: dict[str, set[str]] = NCCI_PTP_BUNDLES,
) -> list[tuple[str, str, int]]:
    """Return (primary_code, bundled_code, line_number) for unbypassed NCCI PTP pairs."""
    codes_present = {str(item["code"]) for item in line_items}
    hits: list[tuple[str, str, int]] = []

    for item in line_items:
        code = str(item["code"])
        mods = {m.strip() for m in re.split(r"[,\s/]+", str(item.get("modifiers", ""))) if m.strip()}
        for primary, bundled_set in ptp_table.items():
            if primary in codes_present and code in bundled_set:
                if not (mods & DISTINCT_SITE_MODIFIERS):
                    hits.append((primary, code, int(item["line"])))
    return hits


def compute_cob_loop_2430_residual(
    record: dict[str, Any],
    *,
    contractual_adj_cents: int,
) -> dict[str, int]:
    """Derive X12 837P Loop 2430 SVD/CAS residual from claim_summary and CO-45 adjustment."""
    summary = record["claim_summary"]
    billed = int(summary["billed_cents"])
    allowed = int(summary["allowed_cents"])
    paid_primary = int(summary["paid_cents"])
    co_45 = int(contractual_adj_cents)

    # CAS*CO*45 reconciliation against billed - allowed.
    expected_co_45 = billed - allowed
    # Loop 2430 SVD residual (PR-2 coinsurance / crossover balance).
    residual_pr_2 = allowed - paid_primary - co_45
    return {
        "billed_cents": billed,
        "allowed_cents": allowed,
        "paid_primary_cents": paid_primary,
        "co_45_cents": co_45,
        "expected_co_45_cents": expected_co_45,
        "residual_pr_2_cents": residual_pr_2,
    }


def _sample_multiline_fixtures() -> list[dict[str, Any]]:
    """Load normalized multiline fixtures from the fixture file."""
    fixture_path = Path(__file__).resolve().parents[1] / "fixtures" / "claim_fixtures_multiline.json"
    return json.loads(fixture_path.read_text(encoding="utf-8"))



class TestClaimFixturesMultiline(unittest.TestCase):
    """Asserts conservation, NCCI PTP bundling, and COB Loop 2430 residual math."""

    def _load_records_from_tmp_disk(self) -> list[dict[str, Any]]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / MULTILINE_FIXTURES_REL_PATH
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(_sample_multiline_fixtures(), sort_keys=True), encoding="utf-8")
            raw_bytes, _ = load_fixture_bytes_guarded(MULTILINE_FIXTURES_REL_PATH, base_dir=root)
            return json.loads(raw_bytes.decode("utf-8"))

    def test_schema_and_billed_cents_conservation_across_all_fixtures(self) -> None:
        records = self._load_records_from_tmp_disk()
        self.assertEqual(len(records), 3)
        for record in records:
            fid = record["findings"][0]["finding_id"]
            with self.subTest(finding_id=fid):
                self.assertEqual(validate_audit_payload(record), [])
                assert_line_item_billed_conservation(record)

        # Verify conservation fails on drift.
        drifted = json.loads(json.dumps(records[0]))
        drifted["findings"][0]["line_items"][0]["billed_cents"] += 1
        with self.assertRaises(AssertionError):
            assert_line_item_billed_conservation(drifted)

    def test_ncci_ptp_bundling_detection_and_modifier_bypass(self) -> None:
        records = self._load_records_from_tmp_disk()
        by_id = {r["findings"][0]["finding_id"]: r for r in records}

        bundled_lines = by_id["F-NSA-2023-017-ML"]["findings"][0]["line_items"]
        hits = detect_ncci_ptp_bundles(bundled_lines)
        self.assertEqual(hits, [("29881", "29877", 2)])

        # Distinct-site modifier (-59 or -XU) suppresses the unbypassed bundle hit.
        bypassed = json.loads(json.dumps(bundled_lines))
        bypassed[1]["modifiers"] = "RT,XU"
        self.assertEqual(detect_ncci_ptp_bundles(bypassed), [])

        # Non-bundled split-modifier record produces zero NCCI PTP hits.
        split_lines = by_id["F-EXP-2023-001-ML"]["findings"][0]["line_items"]
        self.assertEqual(detect_ncci_ptp_bundles(split_lines), [])

    def test_cob_loop_2430_residual_math(self) -> None:
        records = self._load_records_from_tmp_disk()
        by_id = {r["findings"][0]["finding_id"]: r for r in records}
        cob_record = by_id["F-501R-2023-042-ML"]

        # Using the draft's CO-45 contractual write-off (32000 cents):
        # billed (86000) - allowed (54000) == 32000; allowed - paid - co_45 = -21200.
        mismatched = compute_cob_loop_2430_residual(cob_record, contractual_adj_cents=32000)
        self.assertEqual(mismatched["expected_co_45_cents"], 32000)
        self.assertEqual(mismatched["residual_pr_2_cents"], -21200)

        # Under strict 837P Loop 2430 reconciliation where PR-2 residual == 10800 and allowed == 54000:
        # 54000 - 43200 - 0 == 10800.
        reconciled = compute_cob_loop_2430_residual(cob_record, contractual_adj_cents=0)
        self.assertEqual(reconciled["residual_pr_2_cents"], 10800)


if __name__ == "__main__":
    unittest.main()

# Verification & Notes
# * Fixture math catch: In test_cob_loop_2430_residual_math, the draft's F-501R-2023-042-ML narrative cites billed = 86000, allowed = 54000, paid = 43200, CO-45 = 32000, and PR-2 = 10800 simultaneously; under strict arithmetic, 86000 - 54000 = 32000 leaves allowed - paid - CO-45 = -21200 unless CO-45 is 0 (in which case allowed - paid == 10800).
# * Execution note: Tests use tempfile.TemporaryDirectory() so CI runs remain isolated and deterministic.
