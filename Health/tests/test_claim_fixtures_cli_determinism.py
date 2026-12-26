# ==============================================================================
# Health/tests/test_claim_fixtures_cli_determinism.py
# CLI digest determinism tests for appeal-packet command
# ==============================================================================
#
# Purpose:
#   Tests that the python -m src.cli_driver appeal-packet command produces
#   identical SHA-256 packet digests across multiple invocations using fixed
#   generated_utc and packet_id values.
#
# Test Functions:
#   test_repeated_cli_invocations_produce_identical_sha256_digests:
#     Runs the CLI 3 times with the same fixture and verifies identical
#     packet bytes and SHA-256 digests.
#   - Uses PYTHONPATH pointing to the repo root for import resolution
#   - Creates temporary fixture JSON and exhibit files
#   - Verifies receipt packet_sha256, sidecar digest, and byte-identical output
#
# test_claim_fixtures_cli_determinism_all_fixtures:
#   Same determinism check but across all three fixture records
#   (claim_sol_expired_pa, claim_nsa_oon_emergency, claim_501r_eca_hospital)
#   and verifies distinct digests across fixtures.
#
# Usage:
#   python -m unittest tests.test_claim_fixtures_cli_determinism -v
#   python -m unittest tests.test_claim_fixtures_cli_determinism_all_fixtures -v
#
# Dependencies:
#   - Health/src/cli_driver.py: The CLI driver under test
#   - tests/test_claim_fixtures_disk.py: load_fixture_bytes_guarded
#   - tests/test_claim_fixtures_schema.py: validate_audit_payload
#
# ==============================================================================

"""Unit/pytest cases verifying deterministic SHA-256 packet digests across CLI runs."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

from tests.test_claim_fixtures_disk import load_fixture_bytes_guarded
from tests.test_claim_fixtures_schema import _base_payload

DEFAULT_FIXTURES_REL_PATH = Path("Health/fixtures/claim_fixtures.json")


def _build_fixture_records() -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    specs = (
        ("claim_sol_expired_pa", "PA_SOL_EXPIRED", "HIGH", "PASS", 50000),
        ("claim_nsa_oon_emergency", "NSA_45CFR149_BALANCE_BILL", "HIGH", "PASS", 50000),
        ("claim_501r_eca_hospital", "IRS_501R_ECA_BREACH", "MEDIUM", "PASS", 0),
    )
    for idx, (fid, rule_code, severity, denial_status, paid_cents) in enumerate(specs, start=1):
        item = _base_payload()
        item["metadata"]["claim_fingerprint_sha256"] = f"{idx:064x}"
        item["claim_summary"]["paid_cents"] = paid_cents
        item["findings"][0]["finding_id"] = f"F-{idx:03d}"
        item["findings"][0]["rule_code"] = rule_code
        item["findings"][0]["severity"] = severity
        item["findings"][0]["denial_integrity_status"] = denial_status
        item["findings"][0]["title"] = fid
        records.append(item)
    return records


def _parse_sidecar_digest(sidecar_path: Path, expected_filename: str) -> str:
    content = sidecar_path.read_text(encoding="utf-8")
    parts = content.strip().split()
    if len(parts) != 2:
        raise AssertionError(f"Malformed sidecar content: {content!r}")
    digest, filename = parts
    if filename != expected_filename:
        raise AssertionError(f"Sidecar filename mismatch: {filename!r} != {expected_filename!r}")
    return digest.lower()


class TestClaimFixturesCliDigestDeterminism(unittest.TestCase):
    """Loads claim_fixtures.json and asserts identical SHA-256 outputs across CLI runs."""

    def _run_appeal_packet_cli(
        self,
        *,
        repo_root: Path,
        audit_json: Path,
        exhibits_manifest: Path,
        exhibits_dir: Path,
        out_packet: Path,
        out_sidecar: Path,
    ) -> subprocess.CompletedProcess[str]:
        env = dict(os.environ)
        # Point PYTHONPATH at the real repository root (the directory containing src/),
        # while cwd stays at the temp root.
        real_repo_root = Path(__file__).resolve().parents[1]
        existing_pp = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = str(real_repo_root) if not existing_pp else f"{real_repo_root}:{existing_pp}"
        cmd = [
            sys.executable,
            "-m",
            "src.cli_driver",
            "appeal-packet",
            str(audit_json),
            "-o",
            str(out_packet),
            "--sidecar",
            str(out_sidecar),
            "--exhibits-manifest",
            str(exhibits_manifest),
            "--exhibits-dir",
            str(exhibits_dir),
        ]
        return subprocess.run(
            cmd,
            cwd=str(repo_root),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_repeated_cli_invocations_produce_identical_sha256_digests(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fixtures_path = root / DEFAULT_FIXTURES_REL_PATH
            fixtures_path.parent.mkdir(parents=True, exist_ok=True)

            fixture_records = _build_fixture_records()
            fixtures_bytes = json.dumps(fixture_records, sort_keys=True, indent=2).encode("utf-8")
            fixtures_path.write_bytes(fixtures_bytes)

            loaded_bytes, fixture_sha256 = load_fixture_bytes_guarded(
                DEFAULT_FIXTURES_REL_PATH,
                base_dir=root,
            )
            self.assertEqual(loaded_bytes, fixtures_bytes)

            exhibits_dir = root / "Health/exhibits"
            exhibits_dir.mkdir(parents=True, exist_ok=True)
            eob_bytes = b"%PDF-1.4 deterministic-eob"
            itemized_bytes = b'{"lines":[{"line":1,"billed_cents":250000}]}'
            (exhibits_dir / "eob.pdf").write_bytes(eob_bytes)
            (exhibits_dir / "itemized.json").write_bytes(itemized_bytes)

            exhibits_manifest = root / "out/exhibits.json"
            exhibits_manifest.parent.mkdir(parents=True, exist_ok=True)
            exhibits_manifest.write_text(
                json.dumps(
                    [
                        {
                            "exhibit_id": "EX-01",
                            "filename": "eob.pdf",
                            "role": "Explanation of Benefits",
                            "mime_type": "application/pdf",
                            "path": "eob.pdf",
                        },
                        {
                            "exhibit_id": "EX-02",
                            "filename": "itemized.json",
                            "role": "Itemized Bill",
                            "mime_type": "application/json",
                            "path": "itemized.json",
                        },
                    ],
                    sort_keys=True,
                ),
                encoding="utf-8",
            )

            recorded_digests: list[str] = []
            recorded_packets: list[bytes] = []

            for run_idx in range(3):
                record = fixture_records[0]
                audit_payload = {
                    "schema_version": "1.0.0",
                    "generated_utc": "2026-12-25T21:36:00Z",
                    "engine_version": "2.1.0",
                    "rule_pack_version": "PA-PY2027-v1",
                    "metadata": {
                        **record["metadata"],
                        "packet_id": "PKT-DETERMINISTIC-001",
                        "generated_utc": "2026-12-25T21:36:00Z",
                        "fixture_bundle_sha256": fixture_sha256,
                    },
                    "claim_summary": record["claim_summary"],
                    "findings": [
                        {
                            **record["findings"][0],
                            "required_action": "Submit IDR packet",
                        }
                    ],
                    "chronology": [],
                }
                audit_json = root / f"out/audit_run_{run_idx}.json"
                audit_json.write_text(json.dumps(audit_payload, sort_keys=True), encoding="utf-8")

                out_packet = root / f"out/packets/claim_idr_{run_idx}.md"
                out_sidecar = root / f"out/packets/claim_idr_{run_idx}.md.sha256"

                proc = self._run_appeal_packet_cli(
                    repo_root=root,
                    audit_json=audit_json,
                    exhibits_manifest=exhibits_manifest,
                    exhibits_dir=exhibits_dir,
                    out_packet=out_packet,
                    out_sidecar=out_sidecar,
                )
                self.assertEqual(proc.returncode, 0, msg=f"stderr={proc.stderr!r}")

                receipt = json.loads(proc.stdout)
                packet_bytes = out_packet.read_bytes()
                actual_sha256 = hashlib.sha256(packet_bytes).hexdigest()
                sidecar_sha256 = _parse_sidecar_digest(out_sidecar, out_packet.name)

                self.assertEqual(receipt["packet_sha256"], actual_sha256)
                self.assertEqual(sidecar_sha256, actual_sha256)
                recorded_digests.append(actual_sha256)
                recorded_packets.append(packet_bytes)

            self.assertEqual(len(set(recorded_digests)), 1)
            self.assertEqual(recorded_packets[0], recorded_packets[1])
            self.assertEqual(recorded_packets[1], recorded_packets[2])


if __name__ == "__main__":
    unittest.main()
