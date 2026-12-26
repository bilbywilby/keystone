import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class TestFixturesManifestCliUnsorted(unittest.TestCase):
    def setUp(self) -> None:
        self.repo_root = Path(__file__).resolve().parents[2]
        self.tool_path = self.repo_root / "Health" / "src" / "fixtures_manifest_tool.py"
        self.tmp = tempfile.TemporaryDirectory()
        self.work_dir = Path(self.tmp.name)
        self.fixtures_dir = self.work_dir / "fixtures"
        self.fixtures_dir.mkdir(parents=True, exist_ok=True)

        alpha_bytes = b'[{"id":"alpha"}]\n'
        zulu_bytes = b'[{"id":"zulu"}]\n'
        (self.fixtures_dir / "claim_fixtures_alpha.json").write_bytes(alpha_bytes)
        (self.fixtures_dir / "claim_fixtures_zulu.json").write_bytes(zulu_bytes)

        self.manifest_path = self.fixtures_dir / "fixtures_manifest.json"
        # Intentionally reverse lexicographical order to trigger ordering failure.
        manifest_data = {
            "manifest_version": "1.0.0",
            "schema_version": "1.0.0",
            "hash_algorithm": "sha256",
            "fixtures_dir": "fixtures",
            "entries": [
                {
                    "file": "claim_fixtures_zulu.json",
                    "fixture_family": "zulu",
                    "record_count": 1,
                    "byte_length": len(zulu_bytes),
                    "sha256_raw_utf8": hashlib.sha256(zulu_bytes).hexdigest(),
                    "summary": "Zulu fixture.",
                    "expected_invariants": ["record_count == 1"],
                },
                {
                    "file": "claim_fixtures_alpha.json",
                    "fixture_family": "alpha",
                    "record_count": 1,
                    "byte_length": len(alpha_bytes),
                    "sha256_raw_utf8": hashlib.sha256(alpha_bytes).hexdigest(),
                    "summary": "Alpha fixture.",
                    "expected_invariants": ["record_count == 1"],
                },
            ],
        }
        self.manifest_path.write_text(
            json.dumps(manifest_data, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_verify_exits_nonzero_on_unsorted_manifest(self) -> None:
        env = dict(os.environ)
        env["PYTHONDONTWRITEBYTECODE"] = "1"

        proc = subprocess.run(
            [
                sys.executable,
                str(self.tool_path),
                "--fixtures-dir",
                str(self.fixtures_dir),
                "--manifest",
                str(self.manifest_path),
                "verify",
                "--json",
            ],
            cwd=str(self.work_dir),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertNotEqual(proc.returncode, 0, msg=f"stdout={proc.stdout!r} stderr={proc.stderr!r}")
        combined = (proc.stdout + "\n" + proc.stderr).lower()
        self.assertTrue(
            any(token in combined for token in ("sort", "order", "populate", "normalize", "error", "fail")),
            msg=f"unexpected output on unsorted manifest: {combined!r}",
        )


if __name__ == "__main__":
    unittest.main()
