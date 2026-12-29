import tempfile
import unittest
from pathlib import Path

from wildcards import fault_harness, packet_compiler, redaction_gate


class TestWave178(unittest.TestCase):
    def test_packet_compiler_deterministic_manifest(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "pkt"
            m1 = packet_compiler.compile_packet(
                out,
                case_id="CASE1",
                summary={"claim_id": "C1", "outcome": "FLAGGED"},
                findings=[{"severity": "high", "rule_code": "NSA", "title": "OON balance bill", "citation": "45 CFR 149"}],
                exhibits=[{"exhibit_id": "EX-1", "filename": "eob.pdf", "sha256": "a" * 64}],
                citations=[{"id": "CIT1", "citation": "45 CFR 149", "effective_date": "2022-01-01"}],
                generated_at="2026-12-29T00:00:00Z",
            )
            self.assertIn("packet.md", m1)
            self.assertIn("packet_index.json", m1)
            self.assertTrue((out / "MANIFEST.sha256").exists())
            # deterministic rerun
            m2 = packet_compiler.compile_packet(
                out,
                case_id="CASE1",
                summary={"claim_id": "C1", "outcome": "FLAGGED"},
                findings=[{"severity": "high", "rule_code": "NSA", "title": "OON balance bill", "citation": "45 CFR 149"}],
                exhibits=[{"exhibit_id": "EX-1", "filename": "eob.pdf", "sha256": "a" * 64}],
                citations=[{"id": "CIT1", "citation": "45 CFR 149", "effective_date": "2022-01-01"}],
                generated_at="2026-12-29T00:00:00Z",
            )
            self.assertEqual(m1, m2)

    def test_redaction_gate_fail_closed(self):
        ok = redaction_gate.gate_export_text("No identifiers here.", confidence=1.0, min_confidence=0.9)
        self.assertTrue(ok["ok"])
        bad = redaction_gate.gate_export_text("SSN 123-45-6789", confidence=1.0)
        self.assertFalse(bad["ok"])
        self.assertIn("RESIDUAL_PII", bad["reasons"])
        low = redaction_gate.gate_export_text("clean", confidence=0.5, min_confidence=0.9)
        self.assertEqual(low["status"], "QUARANTINE")
        self.assertIn("LOW_CONFIDENCE", low["reasons"])

    def test_fault_harness_deterministic(self):
        plan = fault_harness.FaultPlan({"write": [None, OSError("ENOSPC")]})
        plan.maybe_fail("write")  # ok
        with self.assertRaises(OSError):
            plan.maybe_fail("write")
        self.assertEqual(plan.calls, ["write", "write"])


if __name__ == "__main__":
    unittest.main()
