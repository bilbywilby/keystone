import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class TestFixturesManifestCliMissing(unittest.TestCase):
    def setUp(self) -> None:
        self.repo_root = Path(__file__).resolve().parents[2]
        self.tool_path = self.repo_root / "Health" / "src" / "fixtures_manifest_tool.py"
        self.tmp = tempfile.TemporaryDirectory()
        self.work_dir = Path(self.tmp.name)
        self.fixtures_dir = self.work_dir / "fixtures"
        self.fixtures_dir.mkdir(parents=True, exist_ok=True)

        missing_bytes = b'[{"id":"missing"}]\n'
        self.manifest_path = self.fixtures_dir / "fixtures_manifest.json"
        manifest_data = {
            "manifest_version": "1.0.0",
            "schema_version": "1.0.0",
            "hash_algorithm": "sha256",
            "fixtures_dir": "fixtures",
            "entries": [
                {
                    "file": "claim_fixtures_missing.json",
                    "fixture_family": "missing",
                    "record_count": 1,
                    "byte_length": len(missing_bytes),
                    "sha256_raw_utf8": hashlib.sha256(missing_bytes).hexdigest(),
                    "summary": "Missing fixture.",
                    "expected_invariants": ["record_count == 1"],
                }
            ],
        }
        self.manifest_path.write_text(
            json.dumps(manifest_data, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_verify_exits_nonzero_on_missing_fixture(self) -> None:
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
            any(
                token in combined
                for token in ("missing", "not found", "no such file", "error", "fail", "does not exist")
            ),
            msg=f"unexpected output on missing fixture: {combined!r}",
        )


if __name__ == "__main__":
    unittest.main()
