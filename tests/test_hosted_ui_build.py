import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "scripts" / "build_hosted_ui.py"
SMOKE = ROOT / "scripts" / "smoke_hosted_ui.py"


class HostedUiBuildTests(unittest.TestCase):
    def test_build_and_smoke_hosted_bundle(self) -> None:
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as td:
            out = Path(td) / "hosted"
            proc = subprocess.run(
                [sys.executable, str(BUILD), "--app-dir", str(ROOT / "app"), "--out-dir", str(out)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertTrue((out / "index.html").is_file())
            self.assertTrue((out / "triage.html").is_file())
            self.assertTrue((out / "404.html").is_file())
            self.assertTrue((out / "sankey_delta.js").is_file())
            self.assertTrue((out / "favicon.svg").is_file())
            self.assertTrue((out / "robots.txt").is_file())
            self.assertTrue((out / "csp-manifest.json").is_file())

            manifest = json.loads((out / "csp-manifest.json").read_text(encoding="utf-8"))
            self.assertNotIn("unsafe-inline", manifest["csp"])
            self.assertIn("script-src 'self'", manifest["csp"])

            smoke = subprocess.run(
                [sys.executable, str(SMOKE), "--dist", str(out)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(smoke.returncode, 0, smoke.stdout + smoke.stderr)
            self.assertIn("OK:", smoke.stdout)

            # Source file:// pages must remain single-file (inline style/script present).
            index_src = (ROOT / "app" / "index.html").read_text(encoding="utf-8")
            self.assertIn("<style>", index_src)
            self.assertIn("<script>", index_src)
            self.assertIn("Content-Security-Policy", index_src)


if __name__ == "__main__":
    unittest.main()
