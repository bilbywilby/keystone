# ==============================================================================
# Health/tests/test_claim_fixtures_cli_determinism_all_fixtures.py
# CLI determinism test across all three base claim_fixtures.json records
# ------------------------------------------------------------------------------
# Purpose:
#   Ensures `python -m src.cli_driver appeal-packet` produces byte-identical
#   packet output and identical SHA-256 digests across repeated invocations for
#   every record in claim_fixtures.json (EXP-2023-001, NSA-2023-017, 501R-2023-042).
#
# What it verifies:
#   - 3 repeated CLI runs per fixture yield identical packet bytes + SHA-256
#   - Sidecar digest matches packet bytes
#   - Digests are distinct across different fixtures (no cross-fixture collision)
#   - stdout JSON receipt is parseable and contains expected packet_sha256
#
# Run:
#   python3 -m unittest Health.tests.test_claim_fixtures_cli_determinism_all_fixtures -v
#   # from Health/ (with repo root on PYTHONPATH as test does internally):
#   python3 -m unittest tests.test_claim_fixtures_cli_determinism_all_fixtures -v
# ==============================================================================
"""Extended CLI digest determinism test covering all three records in claim_fixtures.json."""

from __future__ import annotations

import hashlib
import json
import tempfile
from pathlib import Path
from typing import Any

from tests.test_claim_fixtures_cli_determinism import (
    DEFAULT_FIXTURES_REL_PATH,
    TestClaimFixturesCliDigestDeterminism,
    _build_fixture_records,
    _parse_sidecar_digest,
)
from tests.test_claim_fixtures_disk import load_fixture_bytes_guarded


def _build_audit_payload(
    record: dict[str, Any],
    *,
    fixture_id: str,
    fixture_sha256: str,
    generated_utc: str = "2026-12-25T21:36:00Z",
) -> dict[str, Any]:
    return {
        "schema_version": "1.0.0",
        "generated_utc": generated_utc,
        "engine_version": "2.1.0",
        "rule_pack_version": "PA-PY2027-v1",
        "metadata": {
            **record["metadata"],
            "packet_id": f"PKT-{fixture_id.upper()}",
            "generated_utc": generated_utc,
            "fixture_bundle_sha256": fixture_sha256,
        },
        "claim_summary": record["claim_summary"],
        "findings": [
            {
                **record["findings"][0],
                "required_action": f"Submit packet for {fixture_id}",
            }
        ],
        "chronology": [],
    }


class TestClaimFixturesCliDigestDeterminismAllFixtures(TestClaimFixturesCliDigestDeterminism):
    """Loops over all records in claim_fixtures.json, checks repeat determinism and uniqueness."""

    def test_all_three_fixtures_deterministic_and_distinct_digests(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fixtures_path = root / DEFAULT_FIXTURES_REL_PATH
            fixtures_path.parent.mkdir(parents=True, exist_ok=True)

            fixture_records = _build_fixture_records()
            self.assertEqual(len(fixture_records), 3)

            fixtures_bytes = json.dumps(fixture_records, sort_keys=True, indent=2).encode("utf-8")
            fixtures_path.write_bytes(fixtures_bytes)

            loaded_bytes, fixture_sha256 = load_fixture_bytes_guarded(
                DEFAULT_FIXTURES_REL_PATH,
                base_dir=root,
            )
            self.assertEqual(loaded_bytes, fixtures_bytes)

            exhibits_dir = root / "Health/exhibits"
            exhibits_dir.mkdir(parents=True, exist_ok=True)
            (exhibits_dir / "eob.pdf").write_bytes(b"%PDF-1.4 deterministic-eob")
            (exhibits_dir / "itemized.json").write_bytes(b'{"lines":[{"line":1,"billed_cents":250000}]}')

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

            per_fixture_digests: dict[str, str] = {}

            for record in fixture_records:
                fixture_id = str(record["findings"][0]["title"])
                run_digests: list[str] = []
                run_packets: list[bytes] = []

                for run_idx in range(2):
                    audit_payload = _build_audit_payload(
                        record,
                        fixture_id=fixture_id,
                        fixture_sha256=fixture_sha256,
                    )
                    audit_json = root / f"out/audit_{fixture_id}_run_{run_idx}.json"
                    audit_json.write_text(json.dumps(audit_payload, sort_keys=True), encoding="utf-8")

                    out_packet = root / f"out/packets/{fixture_id}_run_{run_idx}.md"
                    out_sidecar = root / f"out/packets/{fixture_id}_run_{run_idx}.md.sha256"

                    proc = self._run_appeal_packet_cli(
                        repo_root=root,
                        audit_json=audit_json,
                        exhibits_manifest=exhibits_manifest,
                        exhibits_dir=exhibits_dir,
                        out_packet=out_packet,
                        out_sidecar=out_sidecar,
                    )
                    self.assertEqual(proc.returncode, 0, msg=f"fixture={fixture_id} stderr={proc.stderr!r}")

                    receipt = json.loads(proc.stdout)
                    packet_bytes = out_packet.read_bytes()
                    actual_sha256 = hashlib.sha256(packet_bytes).hexdigest()
                    sidecar_sha256 = _parse_sidecar_digest(out_sidecar, out_packet.name)

                    self.assertEqual(receipt["packet_sha256"], actual_sha256)
                    self.assertEqual(sidecar_sha256, actual_sha256)
                    run_digests.append(actual_sha256)
                    run_packets.append(packet_bytes)

                with self.subTest(fixture=fixture_id):
                    self.assertEqual(len(set(run_digests)), 1)
                    self.assertEqual(run_packets[0], run_packets[1])
                per_fixture_digests[fixture_id] = run_digests[0]

            self.assertEqual(
                len(set(per_fixture_digests.values())),
                len(fixture_records),
                msg=f"Expected distinct packet digests across fixtures, got: {per_fixture_digests}",
            )


if __name__ == "__main__":
    unittest.main()
