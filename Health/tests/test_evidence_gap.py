# ==============================================================================
# Health/tests/test_evidence_gap.py
# Unit tests for the Appeal Evidence Gap list (Health/src/evidence_gap.py) — Item 6
# ==============================================================================
"""Tests for the evidence-gap engine.

Covers:
  - loading denial-code evidence requirements
  - computing gaps (attached vs missing) per denial code
  - KH form mapping on each gap
  - extracting denial codes from an audit-engine payload (findings + CARC codes)
  - complete vs incomplete results
  - unknown denial codes handled gracefully
  - JSON/markdown report structure
  - CLI end-to-end (json + markdown + audit payload)
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "evidence_gap.py"

sys.path.insert(0, str(ROOT / "Health"))
sys.path.insert(0, str(ROOT / "Health" / "src"))
from src.evidence_gap import (  # noqa: E402
    EvidenceGap,
    EvidenceGapEngine,
    RULE_CODE_TO_DENIAL_CODE,
    default_engine,
)
from src.schema import ClaimRecord  # noqa: E402

REQUIREMENTS_FILE = ROOT / "Health" / "resources" / "evidence_gap_requirements.json"


class TestRequirementsLoading(unittest.TestCase):
    """The requirements file loads and maps denial codes to evidence items."""

    def test_loads_default_requirements(self):
        engine = default_engine()
        self.assertIn("CO-16", engine.code_requirements)
        self.assertIn("CO-29", engine.code_requirements)
        self.assertIn("NSA_45CFR149_BALANCE_BILL", engine.code_requirements)
        self.assertIn("IRS_501R_ECA_BREACH", engine.code_requirements)

    def test_requirement_fields(self):
        engine = default_engine()
        req = engine.code_requirements["CO-16"]
        self.assertEqual(req["classification"], "MISSING_INFORMATION")
        self.assertGreaterEqual(len(req["requirements"]), 1)
        for item in req["requirements"]:
            self.assertIn("evidence_id", item)
            self.assertIn("label", item)
            self.assertIn("kh_form", item)

    def test_rule_code_mapping(self):
        self.assertEqual(RULE_CODE_TO_DENIAL_CODE["NSA_45CFR149_BALANCE_BILL"], "NSA_45CFR149_BALANCE_BILL")
        self.assertEqual(RULE_CODE_TO_DENIAL_CODE["PA_ZERO_PAYMENT"], "PA_ZERO_PAYMENT")


class TestComputeGap(unittest.TestCase):
    """Gap computation: attached vs missing, KH form mapping."""

    def setUp(self):
        self.engine = default_engine()

    def test_all_attached_complete(self):
        result = self.engine.compute_gap(
            "CLM-001", ["CO-16"], ["EV-EOB", "EV-BILL", "EV-DENIAL"]
        )
        self.assertEqual(result.missing_count, 0)
        self.assertEqual(result.attached_count, 3)
        self.assertTrue(result.complete)

    def test_some_missing(self):
        result = self.engine.compute_gap(
            "CLM-001", ["CO-16"], ["EV-EOB"]
        )
        self.assertEqual(result.missing_count, 2)
        self.assertEqual(result.attached_count, 1)
        self.assertFalse(result.complete)
        missing_ids = {g.evidence_id for g in result.gaps if not g.attached}
        self.assertEqual(missing_ids, {"EV-BILL", "EV-DENIAL"})

    def test_kh_form_mapped_on_gaps(self):
        result = self.engine.compute_gap(
            "CLM-001", ["CO-29"], ["EV-EOB"]
        )
        for g in result.gaps:
            if not g.attached:
                self.assertIn("KH", g.kh_form)
                self.assertNotEqual(g.kh_form, "—")

    def test_multiple_denial_codes(self):
        result = self.engine.compute_gap(
            "CLM-002", ["CO-16", "CO-29"], []
        )
        codes = {g.denial_code for g in result.gaps}
        self.assertEqual(codes, {"CO-16", "CO-29"})
        self.assertGreater(result.missing_count, 0)

    def test_unknown_code_handled_gracefully(self):
        result = self.engine.compute_gap(
            "CLM-003", ["ZZ-999"], []
        )
        self.assertEqual(len(result.gaps), 1)
        self.assertEqual(result.gaps[0].denial_code, "ZZ-999")
        self.assertEqual(result.gaps[0].classification, "UNKNOWN")
        self.assertEqual(result.gaps[0].kh_form, "—")
        self.assertTrue(result.gaps[0].attached)  # no requirements → not a gap

    def test_empty_codes_no_gaps(self):
        result = self.engine.compute_gap("CLM-004", [], [])
        self.assertEqual(result.required_count, 0)
        self.assertEqual(result.missing_count, 0)
        self.assertTrue(result.complete)

    def test_dedupe_and_stable_order(self):
        result = self.engine.compute_gap(
            "CLM-005", ["CO-16", "CO-16"], ["EV-EOB"]
        )
        denial_codes = result.denial_codes
        self.assertEqual(len(denial_codes), len(set(denial_codes)))
        # gaps sorted by denial_code then evidence_id
        keys = [(g.denial_code, g.evidence_id) for g in result.gaps]
        self.assertEqual(keys, sorted(keys))


class TestAuditPayloadIntegration(unittest.TestCase):
    """Extract denial codes from an audit-engine output payload."""

    def setUp(self):
        self.engine = default_engine()

    def test_gap_from_findings_rule_codes(self):
        payload = {
            "record_id": "CLM-AUDIT",
            "findings": [
                {"rule_code": "PA_ZERO_PAYMENT", "severity": "HIGH", "summary": "Zero payment without formal denial code"},
                {"rule_code": "NSA_45CFR149_BALANCE_BILL", "severity": "HIGH", "summary": "OON emergency balance-billing risk"},
            ],
        }
        result = self.engine.gap_from_audit_payload("CLM-AUDIT", payload, [])
        self.assertEqual(result.claim_id, "CLM-AUDIT")
        codes = set(result.denial_codes)
        self.assertIn("PA_ZERO_PAYMENT", codes)
        self.assertIn("NSA_45CFR149_BALANCE_BILL", codes)
        self.assertGreater(result.missing_count, 0)

    def test_gap_from_payload_with_attached(self):
        payload = {
            "record_id": "CLM-AUDIT-2",
            "findings": [
                {"rule_code": "CO-16", "severity": "MEDIUM", "summary": "Missing information denial"}
            ],
        }
        result = self.engine.gap_from_audit_payload("CLM-AUDIT-2", payload, ["EV-EOB", "EV-BILL"])
        self.assertEqual(result.attached_count, 2)
        self.assertEqual(result.missing_count, 1)

    def test_carc_extraction_from_summary(self):
        payload = {
            "record_id": "CLM-CARC",
            "findings": [
                {"rule_code": "OTHER", "severity": "LOW", "summary": "Claim lacks information CO-16 and was denied timely CO-29"}
            ],
        }
        result = self.engine.gap_from_audit_payload("CLM-CARC", payload, [])
        codes = set(result.denial_codes)
        self.assertIn("CO-16", codes)
        self.assertIn("CO-29", codes)

    def test_record_id_from_payload(self):
        # claim_id not provided -> falls back to payload record_id
        payload = {"record_id": "PKT-999", "findings": []}
        result = self.engine.gap_from_audit_payload(None, payload, [])
        self.assertEqual(result.claim_id, "PKT-999")

    def test_claim_id_param_used_when_provided(self):
        payload = {"record_id": "PKT-999", "findings": []}
        result = self.engine.gap_from_audit_payload("CLM-FROM-PARAM", payload, [])
        self.assertEqual(result.claim_id, "CLM-FROM-PARAM")


class TestReportSerialization(unittest.TestCase):
    """to_dict / to_json / to_markdown structure."""

    def setUp(self):
        self.engine = default_engine()
        self.result = self.engine.compute_gap(
            "CLM-SER", ["CO-16"], ["EV-EOB"]
        )

    def test_to_dict_structure(self):
        d = self.result.to_dict()
        self.assertEqual(d["kind"], "evidence_gap_result")
        self.assertEqual(d["claim_id"], "CLM-SER")
        self.assertEqual(d["denial_codes"], ["CO-16"])
        self.assertEqual(d["required_count"], 3)
        self.assertEqual(d["attached_count"], 1)
        self.assertEqual(d["missing_count"], 2)
        self.assertFalse(d["complete"])
        self.assertEqual(len(d["gaps"]), 3)
        g = d["gaps"][0]
        self.assertIn("evidence_id", g)
        self.assertIn("label", g)
        self.assertIn("kh_form", g)
        self.assertIn("status", g)
        self.assertIn(g["status"], {"ATTACHED", "MISSING"})

    def test_json_roundtrip(self):
        data = json.loads(self.result.to_json())
        self.assertEqual(data["claim_id"], "CLM-SER")

    def test_markdown_structure(self):
        md = self.result.to_markdown()
        self.assertIn("# Appeal Evidence Gap List (Item 6)", md)
        self.assertIn("CLM-SER", md)
        self.assertIn("CO-16", md)
        self.assertIn("KH Dispute / Appeal Letter", md)
        self.assertIn("☐", md)  # missing marker
        self.assertIn("☑", md)  # attached marker


class TestCLI(unittest.TestCase):
    """CLI end-to-end."""

    def _run(self, extra_args, fmt="json"):
        cmd = [
            sys.executable, str(SCRIPT),
            "CLM-CLI", "CO-16", "CO-29",
            "--attached", "EV-EOB", "EV-BILL",
            "--format", fmt,
        ] + extra_args
        return subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)

    def test_cli_json(self):
        p = self._run([])
        self.assertEqual(p.returncode, 0, p.stderr)
        obj = json.loads(p.stdout)
        self.assertEqual(obj["claim_id"], "CLM-CLI")
        self.assertEqual(obj["denial_codes"], ["CO-16", "CO-29"])
        self.assertEqual(obj["missing_count"], 4)
        self.assertFalse(obj["complete"])

    def test_cli_markdown(self):
        p = self._run([], fmt="markdown")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("# Appeal Evidence Gap List (Item 6)", p.stdout)
        self.assertIn("CO-16", p.stdout)
        self.assertIn("KH Case Intake Template", p.stdout)

    def test_cli_attached_json(self):
        cmd = [
            sys.executable, str(SCRIPT),
            "CLM-AJ", "CO-16",
            "--attached-json", '["EV-EOB","EV-BILL","EV-DENIAL"]',
            "--format", "json",
        ]
        p = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(p.returncode, 0, p.stderr)
        obj = json.loads(p.stdout)
        self.assertTrue(obj["complete"])
        self.assertEqual(obj["missing_count"], 0)

    def test_cli_no_codes_errors(self):
        cmd = [sys.executable, str(SCRIPT), "CLM-NOCODES"]
        p = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(p.returncode, 2)


if __name__ == "__main__":
    unittest.main()
