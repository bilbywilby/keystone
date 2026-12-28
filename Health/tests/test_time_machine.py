# ==============================================================================
# Health/tests/test_time_machine.py
# Unit tests for the Time-Machine audit (Health/src/time_machine.py) — Item 2
# ==============================================================================
"""Tests for the time-machine: audit under rules in force on the service date,
then diff vs current rules.

Covers:
  - benchmark version selection by service_date
  - fallback when no version window covers a date
  - historical vs current audit + diff (added/removed/severity-changed)
  - TimeMachineResult.changed flag
  - receipt determinism (byte-identical reruns)
  - CLI end-to-end (json + markdown)
"""

import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "time_machine.py"
VERSIONS_DIR = ROOT / "Health" / "benchmarks" / "versions"

sys.path.insert(0, str(ROOT / "Health"))
sys.path.insert(0, str(ROOT / "Health" / "src"))
from src.audit_engine import (  # noqa: E402
    AuditEngine,
    RuleBenchmark,
    diff_reports,
    load_benchmark,
    load_benchmark_versions,
    select_benchmark,
)
from src.schema import ClaimRecord  # noqa: E402
from src.time_machine import (  # noqa: E402
    TimeMachineResult,
    audit_claim_historical,
    time_machine_audit,
)

NSA_SINGLE = ROOT / "Health" / "tests" / "_tmp_nsa_single.json"


def _make_record(record_id, service_date, billed, allowed, paid, denial=None):
    raw = {
        "record_id": record_id,
        "policy_id": "POL-TEST",
        "service_date": service_date.isoformat(),
        "billed_amount": billed,
        "allowed_amount": allowed,
        "paid_amount": paid,
    }
    if denial is not None:
        raw["denial_reason"] = denial
    return ClaimRecord.from_raw_json(raw)


class TestBenchmarkSelection(unittest.TestCase):
    """select_benchmark picks the revision whose window covers the service date."""

    def setUp(self):
        self.versions = load_benchmark_versions(VERSIONS_DIR)
        self.ids = [v.version_id for v in self.versions]

    def test_versions_loaded(self):
        self.assertGreaterEqual(len(self.versions), 2)
        self.assertIn("PA-2022-v1", self.ids)
        self.assertIn("PA-2027-v1", self.ids)

    def test_date_in_2022_window_selects_2022(self):
        # 2023-06-20 falls in PA-2022-v1 (2022-01-01 .. 2023-12-31)
        b = select_benchmark(self.versions, date(2023, 6, 20))
        self.assertEqual(b.version_id, "PA-2022-v1")
        self.assertEqual(b.nsa_max_cost_share_pct, 15.0)

    def test_date_in_2027_window_selects_2027(self):
        # 2025-01-01 falls in PA-2027-v1 (2024-01-01 .. present)
        b = select_benchmark(self.versions, date(2025, 1, 1))
        self.assertEqual(b.version_id, "PA-2027-v1")
        self.assertEqual(b.nsa_max_cost_share_pct, 20.0)

    def test_date_before_all_windows_fallback(self):
        # 2020-01-15 is before every dated window -> no crash, returns a version
        b = select_benchmark(self.versions, date(2020, 1, 15))
        self.assertIsInstance(b, RuleBenchmark)

    def test_boundary_at_effective_start(self):
        # Exactly on PA-2027-v1 effective_start -> selects 2027
        b = select_benchmark(self.versions, date(2024, 1, 1))
        self.assertEqual(b.version_id, "PA-2027-v1")

    def test_boundary_at_effective_end(self):
        # Exactly on PA-2022-v1 effective_end -> still selects 2022 (inclusive)
        b = select_benchmark(self.versions, date(2023, 12, 31))
        self.assertEqual(b.version_id, "PA-2022-v1")


class TestDiffReports(unittest.TestCase):
    """diff_reports splits violations into added/removed/severity-changed."""

    def test_identical_reports_no_diff(self):
        r = _make_record("R1", date(2023, 6, 20), 9800, 3500, 2100, "other")
        eng = AuditEngine(select_benchmark(load_benchmark_versions(VERSIONS_DIR), date(2023, 6, 20)))
        a = eng.audit(r)
        b = eng.audit(r)
        d = diff_reports(a, b)
        self.assertEqual(d["added"], [])
        self.assertEqual(d["removed"], [])
        self.assertEqual(d["severity_changed"], [])

    def test_added_and_removed_detected(self):
        # Build two reports with distinct violations by using different engines
        # is awkward; instead construct AuditReports directly.
        from src.audit_engine import AuditReport, AuditViolation

        hist = AuditReport(
            claim_record=_make_record("H", date(2023, 1, 1), 1000, 800, 0),
            violations=[
                AuditViolation("OLD_RULE", "low", "old message", None),
                AuditViolation("SHARED", "high", "shared message", None),
            ],
        )
        curr = AuditReport(
            claim_record=_make_record("C", date(2023, 1, 1), 1000, 800, 0),
            violations=[
                AuditViolation("SHARED", "high", "shared message", None),
                AuditViolation("NEW_RULE", "medium", "new message", None),
            ],
        )
        d = diff_reports(hist, curr)
        self.assertEqual(len(d["added"]), 1)
        self.assertEqual(d["added"][0]["rule_name"], "NEW_RULE")
        self.assertEqual(len(d["removed"]), 1)
        self.assertEqual(d["removed"][0]["rule_name"], "OLD_RULE")
        self.assertEqual(d["severity_changed"], [])

    def test_severity_changed_detected(self):
        from src.audit_engine import AuditReport, AuditViolation

        hist = AuditReport(
            claim_record=_make_record("H", date(2023, 1, 1), 1000, 800, 0),
            violations=[
                AuditViolation("RULE_X", "low", "same message", None),
            ],
        )
        curr = AuditReport(
            claim_record=_make_record("C", date(2023, 1, 1), 1000, 800, 0),
            violations=[
                AuditViolation("RULE_X", "high", "same message", None),
            ],
        )
        d = diff_reports(hist, curr)
        self.assertEqual(len(d["severity_changed"]), 1)
        self.assertEqual(d["severity_changed"][0]["rule_name"], "RULE_X")
        self.assertEqual(d["severity_changed"][0]["historical_severity"], "low")
        self.assertEqual(d["severity_changed"][0]["current_severity"], "high")


class TestTimeMachineAudit(unittest.TestCase):
    """time_machine_audit audits historical + current and diffs them."""

    def test_nsa_2023_claim_uses_2022_historically(self):
        # NSA-2023-017 service_date 2023-06-20 -> historical PA-2022-v1
        result = time_machine_audit(
            _make_record("NSA", date(2023, 6, 20), 9800, 3500, 2100, "out-of-network benefit not available"),
            VERSIONS_DIR,
        )
        self.assertEqual(result.historical_benchmark.version_id, "PA-2022-v1")
        self.assertEqual(result.current_benchmark.version_id, "PA-2027-v1")
        self.assertTrue(result.changed)
        self.assertGreater(len(result.diff["added"]), 0)
        self.assertGreater(len(result.diff["removed"]), 0)

    def test_claim_same_input_hash_both_sides(self):
        result = time_machine_audit(
            _make_record("NSA", date(2023, 6, 20), 9800, 3500, 2100, "other"),
            VERSIONS_DIR,
        )
        h = result.historical_report.receipt
        c = result.current_report.receipt
        self.assertIsNotNone(h)
        self.assertIsNotNone(c)
        self.assertEqual(h.input_hash, c.input_hash)  # same claim audited twice
        self.assertNotEqual(h.rate_table_hash, c.rate_table_hash)  # different rate tables

    def test_changed_flag_false_when_identical(self):
        # A date where historical == current (2027-v1 both sides after 2024-01-01)
        result = time_machine_audit(
            _make_record("R", date(2025, 6, 1), 5000, 4000, 3000, "other"),
            VERSIONS_DIR,
        )
        self.assertEqual(result.historical_benchmark.version_id, "PA-2027-v1")
        self.assertEqual(result.current_benchmark.version_id, "PA-2027-v1")
        self.assertFalse(result.changed)

    def test_to_dict_and_to_json(self):
        result = time_machine_audit(
            _make_record("NSA", date(2023, 6, 20), 9800, 3500, 2100, "other"),
            VERSIONS_DIR,
        )
        d = result.to_dict()
        self.assertEqual(d["kind"], "time_machine_audit")
        self.assertEqual(d["record_id"], "NSA")
        self.assertEqual(d["service_date"], "2023-06-20")
        self.assertTrue(d["changed"])
        self.assertIn("historical", d)
        self.assertIn("current", d)
        self.assertIn("diff", d)
        # JSON round-trip
        json.loads(result.to_json())

    def test_deterministic_rerun(self):
        r1 = time_machine_audit(
            _make_record("NSA", date(2023, 6, 20), 9800, 3500, 2100, "other"),
            VERSIONS_DIR,
        )
        r2 = time_machine_audit(
            _make_record("NSA", date(2023, 6, 20), 9800, 3500, 2100, "other"),
            VERSIONS_DIR,
        )
        self.assertEqual(r1.to_json(), r2.to_json())


class TestAuditClaimHistorical(unittest.TestCase):
    """audit_claim_historical convenience wrapper from a claim file."""

    def test_from_single_claim_file(self):
        # Write a single-claim NSA fixture and run the wrapper.
        record = _make_record("NSA-FILE", date(2023, 6, 20), 9800, 3500, 2100, "out-of-network benefit not available")
        import os
        os.makedirs(ROOT / "Health" / "tests", exist_ok=True)
        tmp = ROOT / "Health" / "tests" / "_tmp_nsa_single.json"
        tmp.write_text(record.to_json(), encoding="utf-8")
        try:
            result = audit_claim_historical(tmp, VERSIONS_DIR)
            self.assertEqual(result.record.record_id, "NSA-FILE")
            self.assertEqual(result.historical_benchmark.version_id, "PA-2022-v1")
        finally:
            try:
                tmp.unlink()
            except OSError:
                pass


class TestCLI(unittest.TestCase):
    """CLI end-to-end: json and markdown output, exit codes."""

    def _run(self, extra_args, fmt="json"):
        cmd = [
            sys.executable,
            str(SCRIPT),
            str(NSA_SINGLE),
            "--versions-dir",
            str(VERSIONS_DIR),
            "--format",
            fmt,
        ] + extra_args
        return subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)

    def setUp(self):
        record = _make_record("NSA-CLI", date(2023, 6, 20), 9800, 3500, 2100, "out-of-network benefit not available")
        NSA_SINGLE.write_text(record.to_json(), encoding="utf-8")

    def tearDown(self):
        try:
            NSA_SINGLE.unlink()
        except OSError:
            pass

    def test_cli_json_reports_changed(self):
        p = self._run([])
        self.assertEqual(p.returncode, 0, p.stderr)
        obj = json.loads(p.stdout)
        self.assertEqual(obj["kind"], "time_machine_audit")
        self.assertEqual(obj["record_id"], "NSA-CLI")
        self.assertTrue(obj["changed"])
        self.assertEqual(obj["service_date"], "2023-06-20")

    def test_cli_markdown_contains_diff_section(self):
        p = self._run([], fmt="markdown")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("# Time-Machine Audit", p.stdout)
        self.assertIn("## Diff: What Would Differ Today?", p.stdout)
        self.assertIn("PA-2022-v1", p.stdout)
        self.assertIn("PA-2027-v1", p.stdout)

    def test_cli_missing_claim_nonzero_exit(self):
        cmd = [sys.executable, str(SCRIPT), str(ROOT / "does_not_exist.json")]
        p = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
        self.assertNotEqual(p.returncode, 0)


if __name__ == "__main__":
    unittest.main()
