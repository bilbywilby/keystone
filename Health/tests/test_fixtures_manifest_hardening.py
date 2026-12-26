import hashlib
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path


def _load_tool():
    repo_root = Path(__file__).resolve().parents[2]
    tool_path = repo_root / "Health" / "src" / "fixtures_manifest_tool.py"
    spec = importlib.util.spec_from_file_location("fixtures_manifest_tool", tool_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load {tool_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class TestFixturesManifestHardening(unittest.TestCase):
    def setUp(self) -> None:
        self.tool = _load_tool()
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.fixtures_dir = self.base / "fixtures"
        self.fixtures_dir.mkdir(parents=True, exist_ok=True)
        self.outside_dir = self.base / "outside"
        self.outside_dir.mkdir(parents=True, exist_ok=True)

        self.valid_fixture = self.fixtures_dir / "claim_fixtures_sample.json"
        self.valid_bytes = b'[{"ok": true}]\n'
        self.valid_fixture.write_bytes(self.valid_bytes)
        self.valid_digest = _sha256_bytes(self.valid_bytes)

        self.outside_fixture = self.outside_dir / "secret.json"
        self.outside_fixture.write_bytes(b'[{"secret":"x"}]\n')

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _write_manifest(self, manifest: dict) -> Path:
        manifest_path = self.fixtures_dir / "fixtures_manifest.json"
        manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return manifest_path

    def _manifest(self, file_name: str = "claim_fixtures_sample.json", digest: str | None = None) -> dict:
        return {
            "manifest_version": "1.0.0",
            "schema_version": "1.0.0",
            "hash_algorithm": "sha256",
            "fixtures_dir": "fixtures",
            "entries": [
                {
                    "file": file_name,
                    "fixture_family": "sample",
                    "record_count": 1,
                    "byte_length": len(self.valid_bytes),
                    "sha256_raw_utf8": digest or self.valid_digest,
                    "summary": "Sample fixture.",
                    "expected_invariants": ["record_count == 1"],
                }
            ],
        }

    def test_rejects_symlinked_fixture(self) -> None:
        link_path = self.fixtures_dir / "claim_fixtures_linked.json"
        try:
            os.symlink(self.outside_fixture, link_path)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"symlinks unsupported in environment: {exc}")

        manifest = self._manifest(file_name="claim_fixtures_linked.json", digest=_sha256_bytes(self.outside_fixture.read_bytes()))
        mp = self._write_manifest(manifest)
        issues = self.tool.validate_manifest(self.fixtures_dir, mp, check_canonical=False)
        msgs = " ".join(str(i.get("message","")) + " " + str(i.get("path","")) for i in issues).lower()
        self.assertTrue(any(tok in msgs for tok in ("symlink", "refused", "escape", "realpath")), issues)

    def test_rejects_path_traversal_and_unsafe_paths(self) -> None:
        bad_paths = [
            "../outside/secret.json",
            "sub/../../outside/secret.json",
            "/etc/passwd",
            "sub\\sample.json",
            "./sample.json",
            "",
        ]
        for rel in bad_paths:
            with self.subTest(rel=rel):
                manifest = self._manifest(file_name=rel)
                mp = self._write_manifest(manifest)
                issues = self.tool.validate_manifest(self.fixtures_dir, mp, check_canonical=False)
                self.assertTrue(issues, f"expected issues for {rel!r}")

    def test_rejects_bad_entry_keys_and_types(self) -> None:
        bad_entries = [
            {"file": "claim_fixtures_sample.json"},  # missing keys
            {"file": "claim_fixtures_sample.json", "fixture_family": "x", "record_count": 1, "byte_length": 1, "sha256_raw_utf8": self.valid_digest, "summary": "s", "expected_invariants": ["x"], "extra": "nope"},
        ]
        for entry in bad_entries:
            with self.subTest(entry=entry):
                mp = self._write_manifest({"manifest_version": "1.0.0", "schema_version": "1.0.0", "hash_algorithm": "sha256", "fixtures_dir": "fixtures", "entries": [entry]})
                issues = self.tool.validate_manifest(self.fixtures_dir, mp, check_canonical=False)
                self.assertTrue(issues)

    def test_atomic_json_writer_emits_canonical_format(self) -> None:
        manifest_path = self.fixtures_dir / "fixtures_manifest.json"
        payload = {"z": 1, "a": {"d": 2, "b": 1}}
        self.tool._atomic_write_json(manifest_path, payload)
        raw = manifest_path.read_text(encoding="utf-8")
        self.assertTrue(raw.endswith("\n"))
        self.assertNotIn("\r\n", raw)
        loaded = json.loads(raw)
        self.assertEqual(loaded, payload)


if __name__ == "__main__":
    unittest.main()
