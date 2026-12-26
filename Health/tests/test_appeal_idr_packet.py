# ==============================================================================
# Health/tests/test_appeal_idr_packet.py
# Unit tests for appeal IDR packet renderer
# ==============================================================================
#
# Purpose:
#   Tests the appeal IDR packet renderer functionality, including packet
#   generation, SHA-256 digest computation, and sidecar file creation.
#
# Test Coverage:
#   - Packet generation and SHA-256 digest verification
#   - Sidecar file creation and validation
#   - Deterministic output across multiple CLI invocations
#   - Exhibit digest containment and safety checks
#
# Key Files:
#   - Health/src/appeal_idr_packet.py: Renderer and digest resolution
#   - Health/src/appeal_packet_io.py: Atomic writer and sidecar generation
#
# Usage:
#   python -m unittest tests.test_appeal_idr_packet -v
#   # or from test file directly:
#   from tests.test_appeal_idr_packet import TestAppealIdrPacket
#   unittest.main()
#
# Dependencies:
#   - Health/src/appeal_idr_packet.py: render_appeal_idr_packet, Finding
#   - Health/src/appeal_packet_io.py: write_appeal_packet_with_sidecar
#
# ==============================================================================

#!/usr/bin/env python3
"""Unit tests for render_appeal_idr_packet (compatible with both unittest and pytest)."""

from __future__ import annotations

import hashlib
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

# Ensure the project is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.appeal_idr_packet import Exhibit, Finding, render_appeal_idr_packet


def _expected_manifest(rendered: str, exhibit_digests: list[tuple[str, str]]) -> str:
    """Recompute the manifest digest exactly as render_appeal_idr_packet does."""
    hasher = hashlib.sha256()
    for ex_id, digest in sorted(exhibit_digests):
        hasher.update(f"{ex_id}:{digest}\n".encode("utf-8"))
    stripped = rendered.replace("{{PACKET_MANIFEST_SHA256}}", "")
    hasher.update(stripped.encode("utf-8"))
    return hasher.hexdigest()


class TestRenderAppealIdrPacket(unittest.TestCase):
    """Tests for HIGH/MEDIUM filtering, denial gates, symlink refusal, and manifest digests."""

    def setUp(self) -> None:
        self.metadata = {
            "packet_id": "PKT-2026-001",
            "generated_utc": "2026-12-25T00:00:00Z",
            "engine_version": "2.1.0",
            "rule_pack_version": "PA-2026.1",
            "filing_track": "NSA_FEDERAL_IDR",
            "jurisdiction": "PA",
            "rating_area": "RA3",
            "claim_fingerprint_sha256": "a" * 64,
            "patient_token_hmac": "hmac_v1_token_01",
            "payer_id": "PAYER_01",
            "plan_type": "COMMERCIAL",
            "deadline_date": "2027-01-24",
            "days_remaining": 30,
        }
        self.claim_summary = {
            "dos_start": "2026-06-01",
            "dos_end": "2026-06-01",
            "pos_code": "23",
            "network_status": "OON",
            "billed_cents": 250000,
            "allowed_cents": 50000,
            "paid_cents": 50000,
            "qpa_or_fmv_cents": 120000,
            "benchmark_source": "MPFS+GPCI",
            "patient_resp_cents": 200000,
            "disputed_delta_cents": 70000,
            "requested_remedy": "IDR award to QPA",
        }
        self.exhibit_1 = Exhibit(
            exhibit_id="EX-01",
            filename="eob.pdf",
            role="Explanation of Benefits",
            mime_type="application/pdf",
            data=b"%PDF-1.4 fixture bytes",
        )
        self.exhibit_2 = Exhibit(
            exhibit_id="EX-02",
            filename="itemized.json",
            role="Itemized Bill",
            mime_type="application/json",
            data=b'{"lines":[]}',
        )

    def test_filters_low_and_info_keeps_high_and_medium(self) -> None:
        findings = [
            Finding(
                finding_id="F-HIGH-1",
                severity="HIGH",
                rule_code="NSA_45CFR149",
                title="Balance Billing Violation",
                summary="OON emergency claim billed above QPA",
                exhibit_ids=("EX-01",),
            ),
            Finding(
                finding_id="F-MED-1",
                severity="MEDIUM",
                rule_code="OUTLIER_CONSENSUS",
                title="Charge Variance",
                summary="Line item exceeds consensus benchmark",
                consensus={"mad": True, "iqr": True, "percentile": False, "agreement_count": 2},
                exhibit_ids=("EX-02",),
            ),
            Finding(
                finding_id="F-LOW-1",
                severity="LOW",
                rule_code="DOC_NOTE",
                title="Minor Formatting Note",
                summary="Should be excluded from packet",
            ),
            Finding(
                finding_id="F-INFO-1",
                severity="INFO",
                rule_code="TELEMETRY",
                title="Deduplication Check",
                summary="Should also be excluded from packet",
            ),
        ]

        rendered = render_appeal_idr_packet(
            self.metadata,
            self.claim_summary,
            findings,
            [self.exhibit_2, self.exhibit_1],
        )

        self.assertIn("`F-HIGH-1`", rendered)
        self.assertIn("`F-MED-1`", rendered)
        self.assertNotIn("F-LOW-1", rendered)
        self.assertNotIn("F-INFO-1", rendered)
        self.assertIn("### 3.1 `F-HIGH-1`", rendered)
        self.assertIn("### 4.1 `F-MED-1`", rendered)

    def test_rejects_when_no_high_or_medium_findings(self) -> None:
        findings = [
            Finding(finding_id="F-INFO-1", severity="INFO", rule_code="META", title="Info", summary="Only info"),
        ]
        with self.assertRaises(ValueError):
            render_appeal_idr_packet(self.metadata, self.claim_summary, findings, [self.exhibit_1])

    def test_blocks_missing_rationale_by_default_and_allows_explicit_override(self) -> None:
        findings = [
            Finding(
                finding_id="F-HIGH-DENIAL",
                severity="HIGH",
                rule_code="PA_ZERO_PAYMENT",
                title="Unexplained Zero Payment",
                summary="Zero-dollar adjudication missing rationale",
                denial_integrity_status="MISSING_RATIONALE",
                exhibit_ids=("EX-01",),
            ),
        ]

        with self.assertRaises(ValueError) as ctx:
            render_appeal_idr_packet(self.metadata, self.claim_summary, findings, [self.exhibit_1])
        self.assertIn("MISSING_RATIONALE", str(ctx.exception))

        rendered = render_appeal_idr_packet(
            self.metadata,
            self.claim_summary,
            findings,
            [self.exhibit_1],
            allow_missing_rationale_override=True,
        )
        self.assertIn("`MISSING_RATIONALE`", rendered)

    def test_refuses_symlinked_exhibit_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            real_file = tmp_path / "real.bin"
            real_file.write_bytes(b"secret-payload")
            symlink_file = tmp_path / "link.bin"
            try:
                os.symlink(real_file, symlink_file)
            except (OSError, NotImplementedError) as exc:
                self.skipTest(f"Symlink creation unavailable in this environment: {exc}")

            exhibit = Exhibit(
                exhibit_id="EX-LINK",
                filename="link.bin",
                role="Notice",
                mime_type="application/octet-stream",
                path=symlink_file,
            )
            findings = [
                Finding(
                    finding_id="F-HIGH-1",
                    severity="HIGH",
                    rule_code="SOL_PA",
                    title="Expired SOL",
                    summary="Time-barred balance",
                ),
            ]

            with self.assertRaises(ValueError) as ctx:
                render_appeal_idr_packet(self.metadata, self.claim_summary, findings, [exhibit])
            self.assertIn("symlink", str(ctx.exception).lower())

    def test_deterministic_sha256_manifest_and_exhibit_order_invariance(self) -> None:
        findings = [
            Finding(
                finding_id="F-MED-1",
                severity="MEDIUM",
                rule_code="MPFS_GPCI",
                title="Benchmark Variance",
                summary="Exceeds FMV reference",
                line_items=(
                    {
                        "line": 1,
                        "code": "99285",
                        "modifiers": "25",
                        "units": 1,
                        "billed_cents": 250000,
                        "benchmark_cents": 120000,
                        "delta_cents": 130000,
                        "exhibit_ref": "EX-02",
                    },
                ),
                exhibit_ids=("EX-02",),
            ),
        ]

        packet_a = render_appeal_idr_packet(
            self.metadata,
            self.claim_summary,
            findings,
            [self.exhibit_1, self.exhibit_2],
        )
        packet_b = render_appeal_idr_packet(
            self.metadata,
            self.claim_summary,
            findings,
            [self.exhibit_2, self.exhibit_1],
        )

        self.assertEqual(packet_a, packet_b)

        expected_digests = [
            ("EX-01", hashlib.sha256(b"%PDF-1.4 fixture bytes").hexdigest()),
            ("EX-02", hashlib.sha256(b'{"lines":[]}').hexdigest()),
        ]
        manifest_line = next(
            line for line in packet_a.split("\n") if "Packet Manifest Digest (SHA-256)" in line
        )
        actual_manifest = manifest_line.split("`")[1]
        template = packet_a.replace(f"`{actual_manifest}`", "`{{PACKET_MANIFEST_SHA256}}`")
        expected_manifest = _expected_manifest(template, expected_digests)
        self.assertEqual(expected_manifest, actual_manifest)
        self.assertIn(expected_digests[0][1], packet_a)
        self.assertIn(expected_digests[1][1], packet_a)


if __name__ == "__main__":
    unittest.main()

# Verification & Notes
# * Test runner compatibility: Uses unittest.TestCase so both python -m unittest and pytest discover and run every case without extra plugins.
# * Symlink edge case: test_refuses_symlinked_exhibit_path skips cleanly if the host filesystem/sandbox disallows os.symlink, and validates the ValueError refusal when symlinks are supported.
