# ==============================================================================
# Health/tests/test_fixtures_manifest.py
# Contract tests for Health/src/fixtures_manifest_tool.py (stdlib unittest)
# ------------------------------------------------------------------------------
# Purpose:
#   Verifies fixture manifest populate/verify tool: single-descriptor reads,
#   orphan sync scaffolding, atomic summary writes, symlink refusal, and
#   stdout/stderr stream isolation.
#
# Run:
#   python3 -m unittest Health.tests.test_fixtures_manifest -v
#   # from Health/:
#   PYTHONPATH=src python3 -m unittest tests.test_fixtures_manifest -v
# ==============================================================================
"""Contract tests for Health/src/fixtures_manifest_tool.py (stdlib unittest)."""

from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock


def _load_tool_module():
    repo_root = Path(__file__).resolve().parents[2]
    tool_path = repo_root / "Health" / "src" / "fixtures_manifest_tool.py"
    src_dir = str(tool_path.parent)
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)
    spec = importlib.util.spec_from_file_location("fixtures_manifest_tool", tool_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load module from {tool_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


TOOL = _load_tool_module()


def _write_fixture(fixtures_dir: Path, name: str, payload: object) -> bytes:
    raw = (json.dumps(payload, indent=2) + "\n").encode("utf-8")
    target = fixtures_dir / name
    target.write_bytes(raw)
    return raw


def _base_manifest(entries: list[dict]) -> dict:
    return {
        "manifest_version": "1.1.0",
        "schema_version": "1.1.0",
        "hash_algorithm": "sha256",
        "canonicalization": "rfc8785-jcs-v1",
        "fixtures_dir": "Health/fixtures",
        "fixtures": entries,
    }


class TestFixturesManifestTool(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.fixtures_dir = Path(self._tmp.name) / "fixtures"
        self.fixtures_dir.mkdir(mode=0o700)
        self.manifest_path = self.fixtures_dir / TOOL.MANIFEST_NAME

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_single_read_validation_passes_and_matches_digests(self) -> None:
        raw = _write_fixture(self.fixtures_dir, "claim_fixtures_sample.json", [{"id": "r1"}])
        manifest = _base_manifest(
            [
                {
                    "file": "claim_fixtures_sample.json",
                    "fixture_family": "sample",
                    "record_count": 1,
                    "sha256_raw_utf8": hashlib.sha256(raw).hexdigest(),
                    "byte_length": len(raw),
                    "summary": "Single-record fixture for verifying single-descriptor validation.",
                    "expected_invariants": ["len(records) == 1"],
                }
            ]
        )
        self.manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

        open_calls: list[tuple[Path, int]] = []
        orig_open = os.open

        def counting_open(path, flags, *args, **kwargs):
            open_calls.append((Path(path), flags))
            return orig_open(path, flags, *args, **kwargs)

        with mock.patch("os.open", side_effect=counting_open):
            issues = TOOL.validate_manifest(self.fixtures_dir, self.manifest_path, check_canonical=False)

        self.assertEqual(issues, [])
        fixture_opens = [p for p, _ in open_calls if p.name == "claim_fixtures_sample.json"]
        self.assertEqual(len(fixture_opens), 1)

    def test_sync_orphans_appends_stub_and_populates_digests(self) -> None:
        raw_known = _write_fixture(self.fixtures_dir, "claim_fixtures_known.json", [{"id": "k1"}])
        raw_orphan = _write_fixture(
            self.fixtures_dir, "claim_fixtures_orphan.json", [{"id": "o1"}, {"id": "o2"}]
        )
        manifest = _base_manifest(
            [
                {
                    "file": "claim_fixtures_known.json",
                    "fixture_family": "known",
                    "record_count": 1,
                    "sha256_raw_utf8": "0" * 64,
                    "byte_length": 0,
                    "summary": "Known fixture entry prior to orphan synchronization.",
                    "expected_invariants": ["record_count == 1"],
                }
            ]
        )
        self.manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

        rc = TOOL.main(
            [
                "--fixtures-dir",
                str(self.fixtures_dir),
                "populate",
                "--sync-orphans",
                "--update-canonical",
            ]
        )
        self.assertEqual(rc, 0)

        updated = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        by_file = {item["file"]: item for item in updated["fixtures"]}
        self.assertIn("claim_fixtures_known.json", by_file)
        self.assertIn("claim_fixtures_orphan.json", by_file)

        self.assertEqual(by_file["claim_fixtures_known.json"]["sha256_raw_utf8"], hashlib.sha256(raw_known).hexdigest())
        self.assertEqual(by_file["claim_fixtures_known.json"]["byte_length"], len(raw_known))

        orphan_entry = by_file["claim_fixtures_orphan.json"]
        self.assertEqual(orphan_entry["fixture_family"], "pending_sync")
        self.assertEqual(orphan_entry["record_count"], 2)
        self.assertEqual(orphan_entry["sha256_raw_utf8"], hashlib.sha256(raw_orphan).hexdigest())
        self.assertEqual(orphan_entry["byte_length"], len(raw_orphan))
        self.assertIn("sha256_canonical_jcs", orphan_entry)

    def test_atomic_summary_file_replaces_existing_content(self) -> None:
        _write_fixture(self.fixtures_dir, "claim_fixtures_tampered.json", [{"id": "t1"}])
        manifest = _base_manifest(
            [
                {
                    "file": "claim_fixtures_tampered.json",
                    "fixture_family": "tampered",
                    "record_count": 1,
                    "sha256_raw_utf8": "f" * 64,
                    "byte_length": 999,
                    "summary": "Intentional digest mismatch to trigger atomic summary write.",
                    "expected_invariants": ["digest_matches"],
                }
            ]
        )
        self.manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

        summary_file = Path(self._tmp.name) / "summary.txt"
        summary_file.write_text("STALE_SENTINEL_CONTENT\n", encoding="utf-8")

        replace_targets: list[tuple[Path, Path]] = []
        orig_replace = os.replace

        def recording_replace(src, dst):
            replace_targets.append((Path(src), Path(dst)))
            return orig_replace(src, dst)

        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()
        with mock.patch("os.replace", side_effect=recording_replace):
            with redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
                rc = TOOL.main(
                    [
                        "--fixtures-dir",
                        str(self.fixtures_dir),
                        "verify",
                        "--summary-file",
                        str(summary_file),
                        "--json",
                    ]
                )

        self.assertEqual(rc, 1)
        self.assertTrue(summary_file.exists())
        written = summary_file.read_text(encoding="utf-8")
        self.assertNotIn("STALE_SENTINEL_CONTENT", written)
        self.assertIn("claim_fixtures_tampered.json", written)
        self.assertTrue(any(dst == summary_file and src != dst for src, dst in replace_targets))

    def test_symlink_fixture_and_manifest_refusal(self) -> None:
        real_file = self.fixtures_dir / "claim_fixtures_real.json"
        real_file.write_text("[]\n", encoding="utf-8")
        link_file = self.fixtures_dir / "claim_fixtures_link.json"
        link_file.symlink_to(real_file)

        manifest = _base_manifest(
            [
                {
                    "file": "claim_fixtures_link.json",
                    "fixture_family": "symlink",
                    "record_count": 0,
                    "sha256_raw_utf8": "0" * 64,
                    "byte_length": 3,
                    "summary": "Symlinked fixture path must be rejected before reading.",
                    "expected_invariants": ["regular_file_only"],
                }
            ]
        )
        self.manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

        issues = TOOL.validate_manifest(self.fixtures_dir, self.manifest_path, check_canonical=False)
        self.assertTrue(any("symlink" in item["message"].lower() for item in issues))

        real_manifest = Path(self._tmp.name) / "real_manifest.json"
        real_manifest.write_text(json.dumps(manifest) + "\n", encoding="utf-8")
        self.manifest_path.unlink()
        self.manifest_path.symlink_to(real_manifest)

        manifest_issues = TOOL.validate_manifest(self.fixtures_dir, self.manifest_path, check_canonical=False)
        self.assertTrue(any("symlink" in item["message"].lower() for item in manifest_issues))

    def test_stdout_stderr_isolation_on_failure(self) -> None:
        raw = _write_fixture(self.fixtures_dir, "claim_fixtures_bad.json", [{"id": "b1"}])
        manifest = _base_manifest(
            [
                {
                    "file": "claim_fixtures_bad.json",
                    "fixture_family": "bad",
                    "record_count": 1,
                    "sha256_raw_utf8": "0" * 64,
                    "byte_length": len(raw),
                    "summary": "Fixture with mismatched hash to test stream separation.",
                    "expected_invariants": ["hash_ok"],
                }
            ]
        )
        self.manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()
        with redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
            rc = TOOL.main(["--fixtures-dir", str(self.fixtures_dir), "verify", "--json"])

        self.assertEqual(rc, 1)
        stdout_text = stdout_buf.getvalue().strip()
        stderr_text = stderr_buf.getvalue()

        receipt = json.loads(stdout_text)
        self.assertFalse(receipt["ok"])
        self.assertGreaterEqual(receipt["error_count"], 1)
        self.assertIn("claim_fixtures_bad.json", stderr_text)
        self.assertNotIn("{", stderr_text.splitlines()[0])



    def test_populate_refuses_orphans_by_default(self) -> None:
        _write_fixture(self.fixtures_dir, "claim_fixtures_known.json", [{"id": "k1"}])
        _write_fixture(self.fixtures_dir, "claim_fixtures_orphan.json", [{"id": "o1"}])
        manifest = _base_manifest([
            {
                "file": "claim_fixtures_known.json",
                "fixture_family": "known",
                "record_count": 1,
                "sha256_raw_utf8": "0" * 64,
                "byte_length": 0,
                "summary": "Known fixture entry only; orphan should be refused.",
                "expected_invariants": ["record_count == 1"],
            }
        ])
        self.manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()
        with redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
            rc = TOOL.main(["--fixtures-dir", str(self.fixtures_dir), "populate"])
        self.assertEqual(rc, 1)
        self.assertIn("orphan", (stderr_buf.getvalue() + stdout_buf.getvalue()).lower())

    def test_tampered_sha_and_byte_length_detected(self) -> None:
        raw = _write_fixture(self.fixtures_dir, "claim_fixtures_sample.json", [{"id": "r1"}])
        manifest = _base_manifest([
            {
                "file": "claim_fixtures_sample.json",
                "fixture_family": "sample",
                "record_count": 1,
                "sha256_raw_utf8": "0" * 64,
                "byte_length": len(raw) + 5,
                "summary": "Tampered digest/length should be detected by verify.",
                "expected_invariants": ["digest_matches"],
            }
        ])
        self.manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        issues = TOOL.validate_manifest(self.fixtures_dir, self.manifest_path, check_canonical=False)
        msgs = " ".join(i["message"] for i in issues)
        self.assertIn("sha256_raw_utf8 mismatch", msgs)
        self.assertIn("byte_length mismatch", msgs)

    def test_record_count_mismatch_detected(self) -> None:
        raw = _write_fixture(self.fixtures_dir, "claim_fixtures_sample.json", [{"id": "r1"}, {"id": "r2"}])
        manifest = _base_manifest([
            {
                "file": "claim_fixtures_sample.json",
                "fixture_family": "sample",
                "record_count": 1,
                "sha256_raw_utf8": hashlib.sha256(raw).hexdigest(),
                "byte_length": len(raw),
                "summary": "Record count mismatch should be detected.",
                "expected_invariants": ["record_count_matches"],
            }
        ])
        self.manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        issues = TOOL.validate_manifest(self.fixtures_dir, self.manifest_path, check_canonical=False)
        self.assertTrue(any("record_count mismatch" in i["message"] for i in issues))

    def test_duplicate_json_key_rejected(self) -> None:
        # duplicate key "a"
        (self.fixtures_dir / "claim_fixtures_dup.json").write_text('{"a":1,"a":2}\n', encoding="utf-8")
        raw = (self.fixtures_dir / "claim_fixtures_dup.json").read_bytes()
        manifest = _base_manifest([
            {
                "file": "claim_fixtures_dup.json",
                "fixture_family": "dup",
                "record_count": 0,
                "sha256_raw_utf8": hashlib.sha256(raw).hexdigest(),
                "byte_length": len(raw),
                "summary": "Duplicate JSON keys must be rejected.",
                "expected_invariants": ["no_duplicate_keys"],
            }
        ])
        self.manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        issues = TOOL.validate_manifest(self.fixtures_dir, self.manifest_path, check_canonical=False)
        self.assertTrue(any("Duplicate JSON key" in i["message"] or "invalid JSON" in i["message"] for i in issues))

    def test_utf8_bom_rejected(self) -> None:
        raw = b"\xef\xbb\xbf" + (json.dumps([{"id": "r1"}]) + "\n").encode("utf-8")
        (self.fixtures_dir / "claim_fixtures_bom.json").write_bytes(raw)
        manifest = _base_manifest([
            {
                "file": "claim_fixtures_bom.json",
                "fixture_family": "bom",
                "record_count": 1,
                "sha256_raw_utf8": hashlib.sha256(raw).hexdigest(),
                "byte_length": len(raw),
                "summary": "UTF-8 BOM must be rejected.",
                "expected_invariants": ["no_bom"],
            }
        ])
        self.manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        issues = TOOL.validate_manifest(self.fixtures_dir, self.manifest_path, check_canonical=False)
        self.assertTrue(any("BOM" in i["message"] for i in issues))


    def test_populate_json_receipt_stdout(self) -> None:
        raw = _write_fixture(self.fixtures_dir, "claim_fixtures_known.json", [{"id": "k1"}])
        manifest = _base_manifest([
            {
                "file": "claim_fixtures_known.json",
                "fixture_family": "known",
                "record_count": 1,
                "sha256_raw_utf8": "0" * 64,
                "byte_length": 0,
                "summary": "Known fixture entry for populate json receipt test.",
                "expected_invariants": ["record_count == 1"],
            }
        ])
        self.manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()
        with redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
            rc = TOOL.main(["--fixtures-dir", str(self.fixtures_dir), "populate", "--json"])
        self.assertEqual(rc, 0)
        receipt = json.loads(stdout_buf.getvalue())
        self.assertTrue(receipt["ok"])
        self.assertEqual(receipt["entries"], 1)
        self.assertEqual(stderr_buf.getvalue(), "")


    def test_verify_fails_when_manifest_entries_unsorted(self) -> None:
        _write_fixture(self.fixtures_dir, "claim_fixtures_b.json", [{"id": "b"}])
        _write_fixture(self.fixtures_dir, "claim_fixtures_a.json", [{"id": "a"}])
        manifest = _base_manifest([
            {
                "file": "claim_fixtures_b.json",
                "fixture_family": "b",
                "record_count": 1,
                "sha256_raw_utf8": "0" * 64,
                "byte_length": 0,
                "summary": "b",
                "expected_invariants": ["record_count == 1"],
            },
            {
                "file": "claim_fixtures_a.json",
                "fixture_family": "a",
                "record_count": 1,
                "sha256_raw_utf8": "0" * 64,
                "byte_length": 0,
                "summary": "a",
                "expected_invariants": ["record_count == 1"],
            },
        ])
        key = "entries" if "entries" in manifest else "fixtures"
        raw_a = (self.fixtures_dir / "claim_fixtures_a.json").read_bytes()
        raw_b = (self.fixtures_dir / "claim_fixtures_b.json").read_bytes()
        manifest[key][0]["sha256_raw_utf8"] = hashlib.sha256(raw_b).hexdigest()
        manifest[key][0]["byte_length"] = len(raw_b)
        manifest[key][1]["sha256_raw_utf8"] = hashlib.sha256(raw_a).hexdigest()
        manifest[key][1]["byte_length"] = len(raw_a)
        self.manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()
        with redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
            rc = TOOL.main(["--fixtures-dir", str(self.fixtures_dir), "--manifest", str(self.manifest_path), "verify", "--json"])
        self.assertEqual(rc, 1)
        receipt = json.loads(stdout_buf.getvalue())
        self.assertFalse(receipt["ok"])
        self.assertTrue(any("sorted" in e.get("message", "") for e in receipt["errors"]))



    def test_verify_fails_on_duplicate_digest(self) -> None:
        same = b'[{"id":"same"}]\n'
        (self.fixtures_dir / "claim_fixtures_a.json").write_bytes(same)
        (self.fixtures_dir / "claim_fixtures_b.json").write_bytes(same)
        manifest = _base_manifest([
            {
                "file": "claim_fixtures_a.json",
                "fixture_family": "a",
                "record_count": 1,
                "sha256_raw_utf8": hashlib.sha256(same).hexdigest(),
                "byte_length": len(same),
                "summary": "a",
                "expected_invariants": ["record_count == 1"],
            },
            {
                "file": "claim_fixtures_b.json",
                "fixture_family": "b",
                "record_count": 1,
                "sha256_raw_utf8": hashlib.sha256(same).hexdigest(),
                "byte_length": len(same),
                "summary": "b",
                "expected_invariants": ["record_count == 1"],
            },
        ])
        self.manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()
        with redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
            rc = TOOL.main(["--fixtures-dir", str(self.fixtures_dir), "--manifest", str(self.manifest_path), "verify", "--json"])
        self.assertEqual(rc, 1)
        receipt = json.loads(stdout_buf.getvalue())
        self.assertFalse(receipt["ok"])
        self.assertTrue(any("duplicate sha256_raw_utf8" in e.get("message", "") for e in receipt["errors"]))
if __name__ == "__main__":
    unittest.main()
