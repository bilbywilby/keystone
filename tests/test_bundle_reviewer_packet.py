import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class BundleReviewerPacketTests(unittest.TestCase):
    def test_bundle_writes_verifiable_manifest(self) -> None:
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as td:
            td = Path(td)
            src = td / "src"
            src.mkdir()
            (src / "a.txt").write_text("hello\n", encoding="utf-8")
            (src / "b.txt").write_text("world\n", encoding="utf-8")
            out = td / "out"
            r = subprocess.run(
                [sys.executable, str(ROOT / "scripts/bundle_reviewer_packet.py"),
                 "--out-dir", str(out),
                 "--file", str(src / "a.txt"),
                 "--file", str(src / "b.txt")],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            manifest = out / "MANIFEST.sha256"
            self.assertTrue(manifest.exists())
            v = subprocess.run(["sha256sum", "-c", "MANIFEST.sha256"], cwd=out, capture_output=True, text=True)
            self.assertEqual(v.returncode, 0, v.stdout + v.stderr)


if __name__ == "__main__":
    unittest.main()
