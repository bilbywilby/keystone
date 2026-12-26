"""Repo-compatible negative invariant tests (uses real repo validators)."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    if spec is None or spec.loader is None:
        raise RuntimeError(rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MANIFEST_TOOL = _load("fixtures_manifest_tool", "Health/src/fixtures_manifest_tool.py")
SCHEMA_TEST = _load("test_claim_fixtures_schema", "Health/tests/test_claim_fixtures_schema.py")


class TestNegativeInvariantsRepoCompat(unittest.TestCase):
    def test_manifest_rejects_missing_sha256_raw_utf8(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            fx = d / "claim_fixtures_a.json"
            fx.write_text('[{"id":1}]\n', encoding="utf-8")
            raw = fx.read_bytes()
            manifest = d / "fixtures_manifest.json"
            manifest.write_text(json.dumps({
                "manifest_version": "1.0.0",
                "schema_version": "1.0.0",
                "hash_algorithm": "sha256",
                "fixtures_dir": "fixtures",
                "entries": [{
                    "file": "claim_fixtures_a.json",
                    "fixture_family": "a",
                    "record_count": 1,
                    "byte_length": len(raw),
                    # sha256_raw_utf8 intentionally missing
                    "summary": "x",
                    "expected_invariants": ["record_count == 1"],
                }]
            }) + "\n", encoding="utf-8")
            issues = MANIFEST_TOOL.validate_manifest(d, manifest, check_canonical=False)
            self.assertTrue(any("sha256_raw_utf8" in i.get("message", "") or "sha256_raw_utf8" in i.get("path", "") for i in issues), issues)

    def test_manifest_rejects_unsorted_entries(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            for name in ["claim_fixtures_b.json", "claim_fixtures_a.json"]:
                (d / name).write_text('[{"id":1}]\n', encoding="utf-8")
            entries = []
            for name in ["claim_fixtures_b.json", "claim_fixtures_a.json"]:
                raw = (d / name).read_bytes()
                entries.append({
                    "file": name, "fixture_family": name, "record_count": 1, "byte_length": len(raw),
                    "sha256_raw_utf8": hashlib.sha256(raw).hexdigest(),
                    "summary": "x", "expected_invariants": ["record_count == 1"],
                })
            manifest = d / "fixtures_manifest.json"
            manifest.write_text(json.dumps({
                "manifest_version": "1.0.0", "schema_version": "1.0.0", "hash_algorithm": "sha256",
                "fixtures_dir": "fixtures", "entries": entries,
            }) + "\n", encoding="utf-8")
            issues = MANIFEST_TOOL.validate_manifest(d, manifest, check_canonical=False)
            self.assertTrue(any("sorted" in i.get("message", "").lower() for i in issues), issues)

    def test_schema_rejects_non_integer_cent_fields(self) -> None:
        base = {
            "schema_version": "1.0.0",
            "record_id": "EXP-2023-001-X",
            "metadata": {"record_id": "EXP-2023-001-X"},
            "claim_summary": {
                "dos_start": "2025-01-01", "dos_end": "2025-01-01",
                "billed_cents": 1000, "allowed_cents": 800, "paid_cents": 600,
                "patient_resp_cents": 200, "disputed_delta_cents": 0,
            },
            "chronology": [],
            "findings": [],
        }
        bad_cases = [
            ("float", {**base, "claim_summary": {**base["claim_summary"], "billed_cents": 10.5}}),
            ("bool", {**base, "claim_summary": {**base["claim_summary"], "paid_cents": True}}),
            ("string", {**base, "claim_summary": {**base["claim_summary"], "allowed_cents": "800"}}),
            ("null", {**base, "claim_summary": {**base["claim_summary"], "patient_resp_cents": None}}),
        ]
        for name, payload in bad_cases:
            with self.subTest(name=name):
                errs = SCHEMA_TEST.validate_audit_payload(payload)
                self.assertTrue(errs, f"expected errors for {name}")


if __name__ == "__main__":
    unittest.main()
