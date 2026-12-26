# ==============================================================================
# test_resources_integrity.py
# Resource JSON integrity checks (stdlib-only)
# ------------------------------------------------------------------------------
# Purpose:
#   Ensures Health/resources/*.json are valid JSON, carry basic metadata, and
#   avoid obvious float money values. Complements fixture manifest checks.
#
# Run:
#   PYTHONPATH="Health:Health/src" python3 -m unittest Health.tests.test_resources_integrity -v
# ==============================================================================

from __future__ import annotations

import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
RESOURCES_DIR = ROOT / "Health" / "resources"


class TestResourcesIntegrity(unittest.TestCase):
    def test_resources_dir_exists(self) -> None:
        self.assertTrue(RESOURCES_DIR.is_dir(), f"missing resources dir: {RESOURCES_DIR}")

    def test_resource_json_files_parse_and_have_metadata(self) -> None:
        files = sorted(RESOURCES_DIR.glob("*.json"))
        self.assertGreaterEqual(len(files), 5, "expected reference resource JSON files")
        for path in files:
            with self.subTest(resource=path.name):
                raw = path.read_text(encoding="utf-8")
                self.assertFalse(raw.startswith("\ufeff"), "UTF-8 BOM not allowed")
                data = json.loads(raw)
                self.assertIsInstance(data, dict, "resource root must be object")
                self.assertIsInstance(data.get("resource"), str)
                self.assertTrue(data.get("resource"), "resource name required")
                self.assertIsInstance(data.get("version"), str)
                self.assertTrue(data.get("version"), "version required")
                # disclaimer recommended for reference/legal-adjacent data
                if "disclaimer" in data:
                    self.assertIsInstance(data["disclaimer"], str)
                    self.assertTrue(data["disclaimer"].strip())

    def test_no_float_money_fields(self) -> None:
        # Heuristic: any key ending with _cents must not be float anywhere.
        def walk(obj, path="root"):
            if isinstance(obj, dict):
                for k, v in obj.items():
                    p = f"{path}.{k}"
                    if isinstance(k, str) and k.endswith("_cents"):
                        self.assertNotIsInstance(v, bool, p)
                        self.assertIsInstance(v, int, f"{p} must be int cents")
                    walk(v, p)
            elif isinstance(obj, list):
                for i, v in enumerate(obj):
                    walk(v, f"{path}[{i}]")
        for path in sorted(RESOURCES_DIR.glob("*.json")):
            with self.subTest(resource=path.name):
                walk(json.loads(path.read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()
