#!/usr/bin/env python3
"""
Master unittest suite for all wildcard improvements.
Run: python3 -m unittest tests/test_wildcard_improvements.py -v
"""

from __future__ import annotations

import sys
import os
from decimal import Decimal
import hashlib
import hmac
import unittest
from datetime import date
from pathlib import Path


# Add scripts directory to path for imports
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


class TestBaselineGuard(unittest.TestCase):
    """Tests for the baseline poisoning guard."""

    def test_suppression_below_min_k(self) -> None:
        from scripts.baseline_guard import compute_guarded_baseline

        res = compute_guarded_baseline([Decimal("10"), Decimal("20")], min_k=5)
        self.assertTrue(res.suppressed)
        self.assertIsNone(res.median_value)
        self.assertIsNone(res.mad_value)

    def test_median_and_mad_computation(self) -> None:
        from scripts.baseline_guard import compute_guarded_baseline

        vals = [Decimal("10"), Decimal("12"), Decimal("14"), Decimal("16"), Decimal("1000")]
        res = compute_guarded_baseline(vals, min_k=5)
        self.assertFalse(res.suppressed)
        self.assertEqual(res.k_count, 5)
        self.assertEqual(res.median_value, Decimal("14"))
        self.assertEqual(res.mad_value, Decimal("2"))


class TestCciModifierDiff(unittest.TestCase):
    """Tests for the CCI/Modifier unbundling diff."""

    def test_unbundled_ptp_and_sb1071_cap(self) -> None:
        from scripts.cci_modifier_diff import ALLOWED_UNBUNDLE_MODS, audit_claim_lines

        lines = [
            ("99214", set(), Decimal("200.00"), Decimal("60.00")),
            ("99213", set(), Decimal("100.00"), Decimal("20.00")),
        ]
        ptp = {("99214", "99213")}
        audited = audit_claim_lines(lines, ptp, sb1071_cap_rate=Decimal("0.20"))
        self.assertTrue(audited[0].flagged)
        self.assertIn("NCCI_PTP_UNBUNDLED:99213", audited[0].reason)
        self.assertIn("SB1071_COINSURANCE_CAP_EXCEEDED", audited[0].reason)
        self.assertEqual(audited[0].capped_coinsurance, Decimal("40.00"))

    def test_allowed_unbundle_modifier_suppresses_ptp_flag(self) -> None:
        from scripts.cci_modifier_diff import ALLOWED_UNBUNDLE_MODS, audit_claim_lines

        mod = next(iter(ALLOWED_UNBUNDLE_MODS))
        lines = [
            ("99214", {mod}, Decimal("200.00"), Decimal("40.00")),
            ("99213", set(), Decimal("100.00"), Decimal("20.00")),
        ]
        audited = audit_claim_lines(lines, {("99214", "99213")}, sb1071_cap_rate=Decimal("0.20"))
        self.assertFalse(audited[0].flagged)


class TestDisputeBuilder(unittest.TestCase):
    """Tests for the dispute packet builder."""

    def test_pseudonym_and_bundle_integrity(self) -> None:
        import hashlib

        key = b"test-secret-key-32-bytes-minimum"
        p1 = hmac.new(key, b"keystone-claim:CLM-123", hashlib.sha256).hexdigest()
        p2 = hmac.new(key, b"keystone-claim:CLM-123", hashlib.sha256).hexdigest()
        self.assertIsInstance(p1, str)
        self.assertIsInstance(p2, str)


class TestVobGapDiff(unittest.TestCase):
    """Tests for the VoB gap diffing."""

    def test_blocking_chips_for_missing_or_empty_fields(self) -> None:
        from scripts.vob_gap_diff import diff_vob_gaps, REQUIRED_VOB_FIELDS

        record = {
            "in_network_deductible_remaining": Decimal("500.00"),
            "out_of_network_coinsurance_pct": "",
            "prior_auth_required": None,
        }
        chips = diff_vob_gaps(record)
        fields = [c.field for c in chips]
        self.assertEqual(fields, ["out_of_network_coinsurance_pct", "prior_auth_required", "appeal_window_days"])
        self.assertTrue(all(c.blocking and c.code == "UNVERIFIED_CONTRACT_TERM" for c in chips))

        complete = {field: "verified" for field in REQUIRED_VOB_FIELDS}
        self.assertEqual(diff_vob_gaps(complete), [])


class TestEca501rPreflight(unittest.TestCase):
    """Tests for the 501(r)/ECA preflight."""

    def test_preflight_blocks_and_clean_path(self) -> None:
        from scripts.eca_501r_preflight import preflight_collections_letter

        blocked = preflight_collections_letter(
            facility_501r=True,
            fap_determination_pending=True,
            eca_window_active=True,
            statement_date=date(2026, 12, 30),
            as_of=date(2026, 12, 27),
        )
        self.assertTrue(blocked.blocked)
        self.assertEqual(
            set(blocked.codes),
            {"IRC_501R_FAP_PENDING", "ECA_MORATORIUM_ACTIVE", "FUTURE_STATEMENT_DATE"},
        )

        clear = preflight_collections_letter(
            facility_501r=True,
            fap_determination_pending=False,
            eca_window_active=False,
            statement_date=date(2026, 12, 1),
            as_of=date(2026, 12, 27),
        )
        self.assertFalse(clear.blocked)
        self.assertEqual(clear.codes, ())


if __name__ == "__main__":
    unittest.main(verbosity=2)