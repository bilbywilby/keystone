import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from wildcards.packet_disclosure_builder import EvidenceFile, PacketDisclosureError, build_dispute_packet, hmac_token


class DisputePacketBuilderTests(unittest.TestCase):
    def setUp(self):
        self.hmac_key = b"test-salted-key-32-bytes-minimum"
        self.base_kwargs = {
            "claim_id": "CLM-2026-001",
            "packet_id": "PKT-01",
            "packet_meta": {"schema_version": 1, "mode": "DIRECT_PAY_UNINSURED", "threshold_bps": 11000, "claim_ref": hmac_token(self.hmac_key, "CLM-2026-001", prefix="clm")},
            "claim_snapshot": [{"line": 1, "cpt": "99214", "billed_cents": 33000}],
            "benchmark_deltas": [{"line": 1, "benchmark_cents": 25000, "delta_cents": 8000, "flagged": True}],
            "statutory_gates": {"fap_screened": True, "nsa_gfe_checked": True},
            "citations": {"citations": [{"citation_id": "CIT-BENCH-REF", "status": "UNVERIFIED_CONTRACT_TERM"}]},
            "dispute_letter_en": "Requesting itemized benchmark review for line 1 above the +10% reference ceiling.",
            "dispute_letter_es": "Solicitud de revision detallada del arancel de referencia para la linea 1.",
            "evidence_files": [EvidenceFile(name="bill.txt", content=b"redacted itemized summary\n")],
            "cohorts": [{"cohort_id": "PA-RA1-99214", "cohort_n": 12, "sensitive": False}],
            "hmac_key": self.hmac_key,
            "checked_at_utc": "2026-12-29T23:34:00Z",
        }

    def test_builds_deterministic_packet_and_valid_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle = build_dispute_packet(output_root=Path(tmp), **self.base_kwargs)
            self.assertTrue((bundle / "MANIFEST.sha256").is_file())
            report = json.loads((bundle / "disclosure_report.json").read_text(encoding="utf-8"))
            self.assertEqual(report["verdict"], "PASS")
            manifest_lines = (bundle / "MANIFEST.sha256").read_text(encoding="utf-8").splitlines()
            paths = [line.split("  ", 1)[1] for line in manifest_lines]
            self.assertEqual(paths, sorted(paths))
            for line in manifest_lines:
                expected_hash, rel = line.split("  ", 1)
                self.assertEqual(hashlib.sha256((bundle / rel).read_bytes()).hexdigest(), expected_hash)

    def test_blocks_raw_pii(self):
        with tempfile.TemporaryDirectory() as tmp:
            kwargs = dict(self.base_kwargs)
            kwargs["dispute_letter_en"] = "Patient SSN 123-45-6789 disputes this charge."
            with self.assertRaises(PacketDisclosureError) as ctx:
                build_dispute_packet(output_root=Path(tmp), **kwargs)
            self.assertEqual({c["id"]: c["status"] for c in ctx.exception.report["checks"]}["DC-PII-HMAC"], "FAIL")

    def test_blocks_low_cohort(self):
        with tempfile.TemporaryDirectory() as tmp:
            kwargs = dict(self.base_kwargs)
            kwargs["cohorts"] = [{"cohort_id": "SMALL-CELL", "cohort_n": 3, "sensitive": False}]
            with self.assertRaises(PacketDisclosureError) as ctx:
                build_dispute_packet(output_root=Path(tmp), **kwargs)
            self.assertEqual({c["id"]: c["status"] for c in ctx.exception.report["checks"]}["DC-COHORT-K"], "FAIL")

    def test_blocks_defamatory_tone(self):
        with tempfile.TemporaryDirectory() as tmp:
            kwargs = dict(self.base_kwargs)
            kwargs["dispute_letter_en"] = "This hospital committed fraud and you are legally required to refund."
            with self.assertRaises(PacketDisclosureError) as ctx:
                build_dispute_packet(output_root=Path(tmp), **kwargs)
            self.assertEqual({c["id"]: c["status"] for c in ctx.exception.report["checks"]}["DC-LEGAL-TONE"], "FAIL")


if __name__ == "__main__":
    unittest.main()
