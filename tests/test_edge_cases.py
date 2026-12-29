#!/usr/bin/env python3
"""Simple edge case tests for baseline guard, CCI modifier diff, and EOB sanitizer."""
from __future__ import annotations

from decimal import Decimal
import unittest

from scripts.baseline_guard import compute_guarded_baseline
from scripts.cci_modifier_diff import audit_claim_lines
from scripts.sanitize_eob import sanitize_eob_text


class TestEdgeCasesBaseline(unittest.TestCase):
    """Edge cases for baseline guard."""

    def test_empty_list(self) -> None:
        res = compute_guarded_baseline([], min_k=1)
        self.assertTrue(res.suppressed)

    def test_single_value_k1(self) -> None:
        res = compute_guarded_baseline([Decimal("100")], min_k=1)
        self.assertFalse(res.suppressed)
        self.assertEqual(res.median_value, Decimal("100"))

    def test_all_identical(self) -> None:
        res = compute_guarded_baseline([Decimal("5")] * 3, min_k=3)
        self.assertFalse(res.suppressed)
        self.assertEqual(res.mad_value, Decimal("0"))


class TestEdgeCasesCci(unittest.TestCase):
    """Edge cases for CCI modifier diff."""

    def test_no_lines(self) -> None:
        audited = audit_claim_lines([], set(), sb1071_cap_rate=None)
        self.assertEqual(audited, [])

    def test_with_allowed_mod(self) -> None:
        lines = [("99214", {"59"}, Decimal("200.00"), Decimal("60.00"))]
        audited = audit_claim_lines(lines, {("99214", "99213")}, sb1071_cap_rate=None)
        self.assertFalse(audited[0].flagged)


class TestEdgeCasesSanitize(unittest.TestCase):
    """Edge cases for EOB sanitizer (human-readable wrapper)."""

    def test_pure_ascii_sanitize(self) -> None:
        result = sanitize_eob_text("CPT 99214 office visit")
        self.assertEqual(result.action, "ok")
        self.assertEqual(result.text, "CPT 99214 office visit")
        self.assertEqual(result.stripped_invisible, 0)

    def test_only_invisible_sanitize(self) -> None:
        result = sanitize_eob_text("\u200bHello\u200bWorld")
        self.assertEqual(result.action, "ok")
        self.assertEqual(result.text, "HelloWorld")
        self.assertGreater(result.stripped_invisible, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
