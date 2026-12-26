import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class TestFixturesManifestCliTamper(unittest.TestCase):
    def setUp(self) -> None:
        self.repo_root = Path(__file__).resolve().parents[2]
        self.tool_path = self.repo_root / "Health" / "src" / "fixtures_manifest_tool.py"
        self.tmp = tempfile.TemporaryDirectory()
        self.work_dir = Path(self.tmp.name)
        self.fixtures_dir = self.work_dir / "fixtures"
        self.fixtures_dir.mkdir(parents=True, exist_ok=True)

        self.fixture_file = self.fixtures_dir / "claim_fixtures_sample.json"
        payload = b'[{"id":"ok"}]\n'
        self.fixture_file.write_bytes(payload)

        real_digest = hashlib.sha256(payload).hexdigest()
        mutated_digest = ("0" if real_digest[0] != "0" else "1") + real_digest[1:]

        self.manifest_path = self.fixtures_dir / "fixtures_manifest.json"
        manifest_data = {
            "manifest_version": "1.0.0",
            "schema_version": "1.0.0",
            "hash_algorithm": "sha256",
            "fixtures_dir": "fixtures",
            "entries": [
                {
                    "file": "claim_fixtures_sample.json",
                    "fixture_family": "sample",
                    "record_count": 1,
                    "byte_length": len(payload),
                    "sha256_raw_utf8": mutated_digest,
                    "summary": "Sample fixture.",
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

    def test_verify_exits_nonzero_on_mutated_digest(self) -> None:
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
            any(token in combined for token in ("mismatch", "sha256", "digest", "error", "fail", "verify")),
            msg=f"unexpected output on tamper failure: {combined!r}",
        )


if __name__ == "__main__":
    unittest.main()
