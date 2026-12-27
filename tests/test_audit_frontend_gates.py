import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class AuditFrontendGatesTests(unittest.TestCase):
    def test_app_html_passes_static_frontend_gates(self) -> None:
        cmd = [
            sys.executable, str(ROOT / "scripts/audit_frontend_gates.py"),
            "--config", str(ROOT / "config/checklist_gates.json"),
            "--asset-root", str(ROOT / "app"),
            "--html", str(ROOT / "app/index.html"),
            "--html", str(ROOT / "app/triage.html"),
            "--html", str(ROOT / "app/404.html"),
        ]
        r = subprocess.run(cmd, capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        obj = json.loads(r.stdout)
        self.assertTrue(obj["ok"])


if __name__ == "__main__":
    unittest.main()
