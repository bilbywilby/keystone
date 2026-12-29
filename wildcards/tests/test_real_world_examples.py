import json
import unittest
from pathlib import Path

from wildcards.wc_api import dispatch

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "tests" / "fixtures" / "wildcards_real_world_examples.jsonl"


class RealWorldExamplesTests(unittest.TestCase):
    def test_fixture_exists_and_has_five_cases(self):
        lines = FIXTURE.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 5)

    def test_real_world_examples_dispatch(self):
        lines = FIXTURE.read_text(encoding="utf-8").splitlines()
        for i, raw in enumerate(lines, start=1):
            case = json.loads(raw)
            action = case["action"]
            result = dispatch(action, case["input"])["result"]
            expected = case["expected"]
            if "ok" in expected:
                self.assertEqual(result.get("ok"), expected["ok"], (i, action))
            if "blocked" in expected:
                self.assertEqual(result.get("blocked"), expected["blocked"], (i, action))
            if "final_demand_cents" in expected:
                self.assertEqual(result.get("final_demand_cents"), expected["final_demand_cents"], (i, action))
            if expected.get("has_result"):
                self.assertIsInstance(result, dict, (i, action))


if __name__ == "__main__":
    unittest.main()
