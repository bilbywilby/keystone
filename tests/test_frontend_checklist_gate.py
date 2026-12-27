import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class FrontendChecklistGateTests(unittest.TestCase):
    def test_gate_file_is_valid_and_release_blockers_are_clear(self) -> None:
        gate = ROOT / "docs" / "frontend_checklist_gate.json"
        obj = json.loads(gate.read_text(encoding="utf-8"))
        self.assertEqual(obj["schema_version"], "1.0.0")
        self.assertTrue(obj["rules"])
        r = subprocess.run(
            [sys.executable, str(ROOT / "scripts/check_frontend_checklist_gate.py"), "--gate", str(gate)],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        out = json.loads(r.stdout)
        self.assertTrue(out["ok"])
        self.assertEqual(out["errors"], [])


if __name__ == "__main__":
    unittest.main()
