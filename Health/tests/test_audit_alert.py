"""Unit tests for scripts/audit_alert.py (monthly metric-change alert gate).

Runs the script as a subprocess and asserts on its JSON output, mirroring the
style used by tests/test_pa_briefing_status.py.

Covers the bug fix: threshold keys are bare metric names ("pennie_enrollment",
not "pennie_enrollment_change_pct"), so alerts now fire when a metric's
absolute percent change meets/exceeds its threshold.
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "audit_alert.py"


def _run(snapshot: dict) -> tuple[int, dict]:
    """Write snapshot to a temp file, run --file, return (returncode, parsed JSON)."""
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "snap.json"
        p.write_text(json.dumps(snapshot), encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--file", str(p)],
            capture_output=True,
            text=True,
            cwd=ROOT,
        )
        return proc.returncode, json.loads(proc.stdout)


class TestAuditAlert(unittest.TestCase):
    """Alerts fire on threshold breach; no alert below threshold or missing data."""

    def test_enrollment_below_threshold_no_alert(self):
        """Dec enrollment -2.43% is under the 10% threshold -> OK, no alert."""
        snap = {
            "audit_date": "2026-12-27",
            "comparison_period": "Previous: 2026-11 | Current: 2026-12",
            "pennie_enrollment": {"previous": 409972, "current": 400000},
            "cms_idr_initiations": "not retrieved",
            "pid_consumer_complaints": "not checked",
        }
        rc, obj = _run(snap)
        self.assertEqual(rc, 0, obj)
        self.assertEqual(obj["overall_status"], "OK")
        self.assertEqual(obj["alerts"], [])
        self.assertEqual(obj["metrics"]["pennie_enrollment"]["change_pct"], -2.43)
        self.assertFalse(obj["metrics"]["pennie_enrollment"]["alert"])

    def test_enrollment_above_threshold_alerts(self):
        """Enrollment -12.19% exceeds 10% -> WARNING + alert (bare metric name key)."""
        snap = {
            "audit_date": "2026-12-27",
            "comparison_period": "Previous: 2026-11 | Current: 2026-12",
            "pennie_enrollment": {"previous": 409972, "current": 360000},
        }
        rc, obj = _run(snap)
        self.assertEqual(rc, 1, obj)
        self.assertEqual(obj["overall_status"], "WARNING")
        self.assertEqual(len(obj["alerts"]), 1)
        self.assertEqual(obj["alerts"][0]["metric"], "pennie_enrollment")
        self.assertEqual(obj["alerts"][0]["threshold_pct"], 10.0)
        self.assertTrue(obj["metrics"]["pennie_enrollment"]["alert"])

    def test_complaints_threshold_is_25_percent(self):
        """Complaints +37.5% exceeds 25% (not 10%) -> alert; +10% does not."""
        snap_high = {
            "audit_date": "2026-12-27",
            "comparison_period": "Previous: 2026-11 | Current: 2026-12",
            "pid_consumer_complaints": {"previous": 80, "current": 110},
        }
        rc, obj = _run(snap_high)
        self.assertEqual(rc, 1, obj)
        self.assertEqual(obj["alerts"][0]["metric"], "pid_consumer_complaints")
        self.assertEqual(obj["alerts"][0]["threshold_pct"], 25.0)
        self.assertTrue(obj["metrics"]["pid_consumer_complaints"]["alert"])

        snap_low = {
            "audit_date": "2026-12-27",
            "comparison_period": "Previous: 2026-11 | Current: 2026-12",
            "pid_consumer_complaints": {"previous": 80, "current": 88},
        }  # +10% < 25%
        rc, obj = _run(snap_low)
        self.assertEqual(rc, 0, obj)
        self.assertEqual(obj["overall_status"], "OK")
        self.assertFalse(obj["metrics"]["pid_consumer_complaints"]["alert"])

    def test_idr_initiations_threshold_is_30_percent(self):
        """IDR initiations +100% exceeds 30% -> alert."""
        snap = {
            "audit_date": "2026-12-27",
            "comparison_period": "Previous: 2026-11 | Current: 2026-12",
            "cms_idr_initiations": {"previous": 10, "current": 20},
        }
        rc, obj = _run(snap)
        self.assertEqual(rc, 1, obj)
        self.assertEqual(obj["alerts"][0]["metric"], "cms_idr_initiations")
        self.assertEqual(obj["alerts"][0]["threshold_pct"], 30.0)

    def test_missing_data_no_alert(self):
        """Null/missing metrics produce no alert (insufficient data)."""
        snap = {
            "audit_date": "2026-12-27",
            "comparison_period": "Previous: 2026-11 | Current: 2026-12",
            "pennie_enrollment": {"previous": None, "current": None},
            "cms_idr_initiations": "not retrieved",
            "pid_consumer_complaints": "not checked",
        }
        rc, obj = _run(snap)
        self.assertEqual(rc, 0, obj)
        self.assertEqual(obj["overall_status"], "OK")
        self.assertEqual(obj["alerts"], [])

    def test_threshold_keys_are_bare_metric_names(self):
        """Regression: keys must not require a '_change_pct' suffix."""
        # The metric name alone is the lookup key; no '_change_pct' variant needed.
        self.assertIn("pennie_enrollment", __import__("scripts.audit_alert", fromlist=["METRIC_THRESHOLDS"]).METRIC_THRESHOLDS)
        self.assertNotIn("pennie_enrollment_change_pct", __import__("scripts.audit_alert", fromlist=["METRIC_THRESHOLDS"]).METRIC_THRESHOLDS)


if __name__ == "__main__":
    unittest.main()
