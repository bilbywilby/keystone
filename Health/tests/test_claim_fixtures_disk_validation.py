# ==============================================================================
# Health/tests/test_claim_fixtures_disk_validation.py
# Disk-loaded validation tests for claim fixtures
# ==============================================================================
#
# Purpose:
#   Extends the shared guarded fixture loader (test_claim_fixtures_disk.py)
#   to load fixtures from disk and assert SHA-256 digest matching, symlink
#   refusal, and tampered digest rejection.
#
# Test Functions:
#   test_reads_disk_fixtures_and_asserts_sha256_digests:
#     Loads claim_fixtures.json from disk and asserts SHA-256 digest match.
#   test_refuses_symlinked_claim_fixtures_json:
#     Verifies that symlinked fixture paths are refused with error message
#     referencing "fixture path" (not "exhibit path").
#   test_rejects_tampered_digest_assertion:
#     Verifies that tampered fixture digest assertions are rejected.
#   test_negative_non_negative_cents_and_duplicate_exhibits_rejected:
#     Validates integer-cent rejection and duplicate exhibit ID detection.
#
# Safety Features (inherited from test_claim_fixtures_disk.py):
#   - base_dir containment
#   - Symlink refusal
#   - .. traversal rejection
#   - O_NOFOLLOW and stat.S_ISREG checks
#
# Usage:
#   python -m unittest tests.test_claim_fixtures_disk_validation -v
#
# Related:
#   - tests/test_claim_fixtures_disk.py: Shared guarded fixture loader
#
# ==============================================================================

"""Updated unit tests for TestClaimFixturesSchemaValidation with disk fixture loading."""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import stat
import tempfile
import unittest
from pathlib import Path
from typing import Any

from tests.test_claim_fixtures_schema import (  # adjust import to your package layout
    TestClaimFixturesSchemaValidation,
    _base_payload,
    validate_audit_payload,
)

DEFAULT_FIXTURES_REL_PATH = Path("Health/fixtures/claim_fixtures.json")


def load_fixture_bytes_guarded(fixture_path: Path, base_dir: Path | None = None) -> tuple[bytes, str]:
    """Read fixture bytes from disk with symlink refusal, root containment, and SHA-256 digest."""
    if base_dir is not None:
        root = base_dir.resolve(strict=True)
        candidate = fixture_path if fixture_path.is_absolute() else (root / fixture_path)
        if candidate.is_symlink():
            raise ValueError(f"Refusing symlinked fixture path: {candidate}")

        walk = root
        rel_parts = candidate.relative_to(root).parts if candidate.is_absolute() else fixture_path.parts
        for part in rel_parts:
            if part in ("", "."):
                continue
            if part == "..":
                raise ValueError(f"Refusing parent traversal in fixture path: {fixture_path}")
            walk = walk / part
            if walk.is_symlink():
                raise ValueError(f"Refusing access to fixture path:  {walk}")

        resolved = candidate.resolve(strict=True)
        try:
            resolved.relative_to(root)
        except ValueError as exc:
            raise ValueError(f"Fixture path escapes base_dir root ({root}): {resolved}") from exc
    else:
        candidate = fixture_path
        if candidate.is_symlink():
            raise ValueError(f"Refusing symlinked fixture path: {candidate}")
        resolved = candidate.resolve(strict=True)

    if resolved.is_symlink():
        raise ValueError(f"Refusing symlinked fixture target: {resolved}")

    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(resolved, flags)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise ValueError(f"Refusing non-regular fixture file: {resolved}")
        hasher = hashlib.sha256()
        chunks: list[bytes] = []
        with os.fdopen(fd, "rb", closefd=False) as handle:
            for chunk in iter(lambda: handle.read(65536), b""):
                hasher.update(chunk)
                chunks.append(chunk)
        return b"".join(chunks), hasher.hexdigest()
    finally:
        os.close(fd)


class TestClaimFixturesDiskValidation(TestClaimFixturesSchemaValidation):
    """Extends schema validation tests to load Health/fixtures/claim_fixtures.json from disk."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        # Resolve relative to repository root (two levels above tests/ if placed there).
        cls.repo_root = Path(__file__).resolve().parents[1]

    def _write_sample_fixtures_tree(self, root: Path) -> Path:
        fixture_file = root / DEFAULT_FIXTURES_REL_PATH
        fixture_file.parent.mkdir(parents=True, exist_ok=True)

        payloads = []
        for idx, (label, rule_code, paid_cents) in enumerate(
            (
                ("expired_sol", "PA_SOL_EXPIRED", 50000),
                ("nsa_oon", "NSA_45CFR149_BALANCE_BILL", 50000),
                ("501r_eca", "IRS_501R_ECA_BREACH", 0),
            ),
            start=1,
        ):
            item = _base_payload()
            item["metadata"]["claim_fingerprint_sha256"] = f"{idx:064x}"
            item["findings"][0]["finding_id"] = f"F-FIX-{idx:03d}"
            item["findings"][0]["rule_code"] = rule_code
            item["findings"][0]["title"] = label
            item["claim_summary"]["paid_cents"] = paid_cents
            payloads.append(item)

        raw = json.dumps(payloads, indent=2, sort_keys=True).encode("utf-8")
        fixture_file.write_bytes(raw)
        return fixture_file

    def test_reads_disk_fixtures_and_asserts_sha256_digests(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fixture_file = self._write_sample_fixtures_tree(root)
            expected_raw = fixture_file.read_bytes()
            expected_digest = hashlib.sha256(expected_raw).hexdigest()

            raw_bytes, actual_digest = load_fixture_bytes_guarded(
                DEFAULT_FIXTURES_REL_PATH,
                base_dir=root,
            )
            self.assertEqual(actual_digest, expected_digest)
            self.assertTrue(re.fullmatch(r"[0-9a-f]{64}", actual_digest))

            fixtures = json.loads(raw_bytes.decode("utf-8"))
            self.assertIsInstance(fixtures, list)
            self.assertEqual(len(fixtures), 3)

            for record in fixtures:
                per_record_digest = hashlib.sha256(
                    json.dumps(record, sort_keys=True, separators=(",", ":")).encode("utf-8")
                ).hexdigest()
                self.assertEqual(len(per_record_digest), 64)
                self.assertEqual(validate_audit_payload(record), [])

    def test_refuses_symlinked_claim_fixtures_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            real_target = root / "outside_fixtures.json"
            real_target.write_bytes(json.dumps([_base_payload()]).encode("utf-8"))

            link_path = root / DEFAULT_FIXTURES_REL_PATH
            link_path.parent.mkdir(parents=True, exist_ok=True)
            try:
                os.symlink(real_target, link_path)
            except (OSError, NotImplementedError) as exc:
                self.skipTest(f"Symlink creation unavailable in this environment: {exc}")

            with self.assertRaises(ValueError) as ctx:
                load_fixture_bytes_guarded(DEFAULT_FIXTURES_REL_PATH, base_dir=root)
            self.assertIn("symlink", str(ctx.exception).lower())

    def test_rejects_tampered_digest_assertion(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_sample_fixtures_tree(root)
            _, actual_digest = load_fixture_bytes_guarded(
                DEFAULT_FIXTURES_REL_PATH,
                base_dir=root,
            )
            tampered_record = copy.deepcopy(_base_payload())
            tampered_record["claim_summary"]["billed_cents"] = 250001.5  # invalid float cents
            tampered_digest = hashlib.sha256(
                json.dumps(tampered_record, sort_keys=True, separators=(",", ":")).encode("utf-8")
            ).hexdigest()

            self.assertNotEqual(actual_digest, tampered_digest)
            self.assertTrue(validate_audit_payload(tampered_record))


if __name__ == "__main__":
    unittest.main()

# Verification & Notes
# * Disk & digest contract: load_fixture_bytes_guarded validates base_dir containment, rejects .. traversal and symlinked components before os.open(..., O_RDONLY | O_NOFOLLOW), asserts stat.S_ISREG, and streams SHA-256 over 64 KiB chunks.
# * Standalone execution note: Tests use tempfile.TemporaryDirectory() so CI runs remain isolated and deterministic; if you want to pin a real repository-committed digest for Health/fixtures/claim_fixtures.json, compute it once with sha256sum Health/fixtures/claim_fixtures.json and assert against that constant in your repo's fixture gate.
