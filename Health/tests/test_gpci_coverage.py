# ==============================================================================
# Health/tests/test_gpci_coverage.py
# Unit tests for GPCI/MPFS coverage map & UnverifiedGpciError (Item 3)
# ==============================================================================
"""Tests for the public GPCI/MPFS coverage map.

Covers:
  - CoverageMap.from_pack_dir loads verified GPCI/MPFS/NCCI data
  - is_rating_area_assessable / is_code_assessable queries
  - UnverifiedGpciError raised for refused areas/codes (fail-closed, no guess)
  - coverage_report() machine-readable output
  - to_markdown() human-readable output
  - empty coverage map refuses everything
  - audit engine integration: MPFS check emits MPFS_GPCI_UNVERIFIED for
    refused pairs and uses verified data for assessable pairs
  - CLI end-to-end (json + markdown + --check)
"""

import json
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "gpci_coverage_map.py"
PACK_DIR = ROOT / "Health" / "fixtures" / "packs_mpfs" / "current"

sys.path.insert(0, str(ROOT / "Health"))
sys.path.insert(0, str(ROOT / "Health" / "src"))
from src.audit_engine import AuditEngine, INITIAL_RULE_BENCHMARK  # noqa: E402
from src.gpci_coverage import (  # noqa: E402
    CoverageMap,
    UnverifiedGpciError,
    VALID_RATING_AREAS,
)
from src.schema import ClaimRecord  # noqa: E402


class TestCoverageMapLoading(unittest.TestCase):
    """Loading verified pack data."""

    def test_loads_current_pack(self):
        cmap = CoverageMap.from_pack_dir(PACK_DIR)
        self.assertGreaterEqual(len(cmap.gpci_by_ra), 1)
        self.assertGreaterEqual(len(cmap.mpfs_by_pair), 1)

    def test_gpci_rows_indexed_by_rating_area(self):
        cmap = CoverageMap.from_pack_dir(PACK_DIR)
        self.assertIn("RA1", cmap.gpci_by_ra)
        self.assertIn("RA3", cmap.gpci_by_ra)
        self.assertEqual(cmap.gpci_by_ra["RA1"]["work_gpci"], "1.000")

    def test_mpfs_rows_indexed_by_pair(self):
        cmap = CoverageMap.from_pack_dir(PACK_DIR)
        self.assertIn(("RA1", "99213"), cmap.mpfs_by_pair)
        self.assertIn(("RA1", "99214"), cmap.mpfs_by_pair)

    def test_missing_pack_dir_is_empty_refuses_all(self):
        with tempfile.TemporaryDirectory() as tmp:
            empty = Path(tmp)
            cmap = CoverageMap.from_pack_dir(empty)
        self.assertEqual(cmap.assessable_rating_areas(), [])
        self.assertEqual(cmap.refused_rating_areas(), sorted(VALID_RATING_AREAS))
        self.assertFalse(cmap.is_rating_area_assessable("RA1"))
        self.assertFalse(cmap.is_code_assessable("RA1", "99213"))


class TestAssessableVsRefused(unittest.TestCase):
    """Assessable vs refused queries."""

    def setUp(self):
        self.cmap = CoverageMap.from_pack_dir(PACK_DIR)

    def test_ra1_assessable(self):
        self.assertTrue(self.cmap.is_rating_area_assessable("RA1"))

    def test_ra3_assessable(self):
        self.assertTrue(self.cmap.is_rating_area_assessable("RA3"))

    def test_ra2_refused(self):
        self.assertFalse(self.cmap.is_rating_area_assessable("RA2"))

    def test_ra4_through_ra9_refused(self):
        for ra in ["RA4", "RA5", "RA6", "RA7", "RA8", "RA9"]:
            self.assertFalse(self.cmap.is_rating_area_assessable(ra))

    def test_ra1_99213_assessable(self):
        self.assertTrue(self.cmap.is_code_assessable("RA1", "99213"))

    def test_ra1_99214_assessable(self):
        self.assertTrue(self.cmap.is_code_assessable("RA1", "99214"))

    def test_ra3_code_refused_despite_gpci(self):
        # RA3 has GPCI but no MPFS for 99213 -> refused to price
        self.assertFalse(self.cmap.is_code_assessable("RA3", "99213"))

    def test_ra2_all_codes_refused(self):
        self.assertFalse(self.cmap.is_code_assessable("RA2", "99213"))

    def test_invalid_rating_area_raises(self):
        with self.assertRaises(UnverifiedGpciError):
            self.cmap.require_rating_area("RA99")

    def test_invalid_hcpcs_raises(self):
        with self.assertRaises(UnverifiedGpciError):
            self.cmap.require_code("RA1", "NOTACODE")

    def test_require_code_refused_raises(self):
        with self.assertRaises(UnverifiedGpciError) as ctx:
            self.cmap.require_code("RA2", "99213")
        self.assertIn("no verified GPCI data", str(ctx.exception))
        self.assertEqual(ctx.exception.rating_area, "RA2")
        self.assertEqual(ctx.exception.hcpcs_code, "99213")

    def test_require_code_assessable_returns_entry(self):
        entry = self.cmap.require_code("RA1", "99213")
        self.assertTrue(entry.assessable)
        self.assertIsNotNone(entry.mpfs)
        self.assertIsNotNone(entry.gpci)

    def test_entry_for_refused_without_raising(self):
        entry = self.cmap.entry_for("RA2", "99213")
        self.assertFalse(entry.assessable)
        self.assertIn("refused to guess", entry.reason)


class TestCoverageReport(unittest.TestCase):
    """Machine-readable coverage report."""

    def setUp(self):
        self.cmap = CoverageMap.from_pack_dir(PACK_DIR)

    def test_report_structure(self):
        report = self.cmap.coverage_report()
        self.assertEqual(report["kind"], "gpci_coverage_map")
        self.assertEqual(report["schema_version"], "1.0.0")
        self.assertEqual(report["policy"], "refuse_to_guess")
        self.assertEqual(report["assessable_count"], 2)  # RA1, RA3
        self.assertEqual(report["refused_count"], 7)
        self.assertEqual(report["total_verified_code_pairs"], 2)

    def test_report_areas_have_assessable_flag(self):
        report = self.cmap.coverage_report()
        self.assertTrue(report["areas"]["RA1"]["assessable"])
        self.assertFalse(report["areas"]["RA2"]["assessable"])
        self.assertEqual(report["areas"]["RA1"]["assessable_codes"], ["99213", "99214"])
        self.assertEqual(report["areas"]["RA3"]["assessable_codes"], [])

    def test_report_json_roundtrip(self):
        report = self.cmap.coverage_report()
        json.loads(json.dumps(report))

    def test_markdown_contains_refused_list(self):
        md = self.cmap.to_markdown()
        self.assertIn("# GPCI/MPFS Coverage Map (Public)", md)
        self.assertIn("Refused Rating Areas", md)
        self.assertIn("RA2", md)
        self.assertIn("RA9", md)
        self.assertIn("refused to guess", md)


class TestAuditEngineIntegration(unittest.TestCase):
    """The audit engine refuses to guess for unverified pairs."""

    def _record(self, ra, code, billed=10000, allowed=8500, paid=5000):
        return ClaimRecord.from_raw_json({
            "record_id": "MPFS-TEST",
            "policy_id": "POL-M",
            "service_date": "2023-06-20",
            "billed_amount": billed,
            "allowed_amount": allowed,
            "paid_amount": paid,
            "rating_area": ra,
            "hcpcs_code": code,
        })

    def test_refused_pair_emits_unverified_finding(self):
        cmap = CoverageMap.from_pack_dir(PACK_DIR)
        engine = AuditEngine(INITIAL_RULE_BENCHMARK, coverage_map=cmap)
        record = self._record("RA2", "99213")  # RA2 has no GPCI -> refused
        report = engine.audit(record)
        unverified = [v for v in report.violations if v.rule_name == "MPFS_GPCI_UNVERIFIED"]
        self.assertEqual(len(unverified), 1)
        self.assertEqual(unverified[0].severity, "info")
        self.assertIn("Refused to guess", unverified[0].message)
        self.assertEqual(unverified[0].claim_field, "hcpcs_code")

    def test_refused_code_in_assessed_area_emits_unverified(self):
        cmap = CoverageMap.from_pack_dir(PACK_DIR)
        engine = AuditEngine(INITIAL_RULE_BENCHMARK, coverage_map=cmap)
        record = self._record("RA3", "99213")  # RA3 has GPCI but no MPFS for 99213
        report = engine.audit(record)
        unverified = [v for v in report.violations if v.rule_name == "MPFS_GPCI_UNVERIFIED"]
        self.assertEqual(len(unverified), 1)
        self.assertIn("no verified MPFS data", unverified[0].message)

    def test_assessable_pair_no_unverified_finding(self):
        cmap = CoverageMap.from_pack_dir(PACK_DIR)
        engine = AuditEngine(INITIAL_RULE_BENCHMARK, coverage_map=cmap)
        record = self._record("RA1", "99213", billed=10000, allowed=3200, paid=3200)
        report = engine.audit(record)
        unverified = [v for v in report.violations if v.rule_name == "MPFS_GPCI_UNVERIFIED"]
        self.assertEqual(len(unverified), 0)

    def test_no_coverage_map_uses_legacy_heuristic(self):
        # No coverage map attached -> legacy fixed-factor path (backward compat)
        engine = AuditEngine(INITIAL_RULE_BENCHMARK)
        record = self._record("RA2", "99213")
        report = engine.audit(record)
        # Legacy path computes MPFS_IN/OUT_NETWORK_DEVIATION, not UNVERIFIED
        unverified = [v for v in report.violations if v.rule_name == "MPFS_GPCI_UNVERIFIED"]
        self.assertEqual(len(unverified), 0)

    def test_missing_rating_area_emits_unverified(self):
        cmap = CoverageMap.from_pack_dir(PACK_DIR)
        engine = AuditEngine(INITIAL_RULE_BENCHMARK, coverage_map=cmap)
        record = self._record(None, "99213")
        report = engine.audit(record)
        unverified = [v for v in report.violations if v.rule_name == "MPFS_GPCI_UNVERIFIED"]
        self.assertEqual(len(unverified), 1)


class TestCLI(unittest.TestCase):
    """CLI end-to-end."""

    def _run(self, extra_args, fmt="markdown"):
        cmd = [
            sys.executable, str(SCRIPT), str(PACK_DIR),
            "--format", fmt,
        ] + extra_args
        return subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)

    def test_markdown_output(self):
        p = self._run([])
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("# GPCI/MPFS Coverage Map (Public)", p.stdout)
        self.assertIn("Refused Rating Areas", p.stdout)

    def test_json_output(self):
        p = self._run([], fmt="json")
        self.assertEqual(p.returncode, 0, p.stderr)
        obj = json.loads(p.stdout)
        self.assertEqual(obj["kind"], "gpci_coverage_map")
        self.assertEqual(obj["policy"], "refuse_to_guess")

    def test_check_assessable(self):
        p = self._run(["--check", "RA1", "99213"], fmt="json")
        self.assertEqual(p.returncode, 0, p.stderr)
        obj = json.loads(p.stdout)
        self.assertTrue(obj["assessable"])
        self.assertEqual(obj["rating_area"], "RA1")
        self.assertEqual(obj["hcpcs_code"], "99213")

    def test_check_refused(self):
        p = self._run(["--check", "RA2", "99213"], fmt="json")
        self.assertEqual(p.returncode, 0, p.stderr)
        obj = json.loads(p.stdout)
        self.assertFalse(obj["assessable"])
        self.assertIn("no verified GPCI data", obj["reason"])

    def test_missing_pack_dir_nonzero_exit(self):
        cmd = [sys.executable, str(SCRIPT), str(ROOT / "does_not_exist")]
        p = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
        self.assertNotEqual(p.returncode, 0)


if __name__ == "__main__":
    unittest.main()
