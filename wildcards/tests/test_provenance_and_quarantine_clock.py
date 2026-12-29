import tempfile
import unittest
from pathlib import Path

from wildcards.intake_bounds import quarantine_record
from wildcards.provenance_gate import verified_mode_violations


class TestProvenanceGate(unittest.TestCase):
    def test_flags_unverified_provenance_fields(self):
        report = {"checks": {"outpatient_cap": {"provenance": "UNVERIFIED_POLICY_FIXTURE"}}}
        v = verified_mode_violations(report)
        self.assertTrue(any(x["reason"] == "UNVERIFIED_PROVENANCE_FIELD" for x in v))

    def test_clean_report_passes(self):
        report = {"checks": {"outpatient_cap": {"provenance": "VERIFIED_PACK:2026-01"}}}
        self.assertEqual(verified_mode_violations(report), [])


class TestQuarantineClock(unittest.TestCase):
    def test_backward_skew_flagged(self):
        with tempfile.TemporaryDirectory() as td:
            q = Path(td) / "q.jsonl"
            quarantine_record(q, reason_code="A", raw_bytes=b"a", received_at="2026-12-29T10:00:00Z")
            rec2 = quarantine_record(q, reason_code="B", raw_bytes=b"b", received_at="2026-12-29T09:00:00Z")
            self.assertEqual(rec2.get("clock_anomaly"), "BACKWARD_SKEW")


if __name__ == "__main__":
    unittest.main()
