import unittest
from wildcards.wc_api import dispatch, SUPPORTED_ACTIONS
from wildcards.action_registry import ACTION_METADATA


class TestCollectorFreezeGuard(unittest.TestCase):
    def test_registered(self):
        self.assertIn("collector_freeze_guard", SUPPORTED_ACTIONS)
        self.assertIn("collector_freeze_guard", ACTION_METADATA)

    def test_collections_prompts_validation(self):
        out = dispatch("collector_freeze_guard", {"account_status":"collections","collector_contacted":True})["result"]
        self.assertTrue(out["collections_signal"])
        self.assertTrue(any("debt-validation" in s.lower() or "validation" in s.lower() for s in out["next_steps"]))


if __name__ == "__main__":
    unittest.main()
