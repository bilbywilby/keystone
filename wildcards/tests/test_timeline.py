import unittest

from wildcards.timeline import synthesize_timeline


class TestTimeline(unittest.TestCase):
    def test_bilingual_next_action(self):
        t = synthesize_timeline([
            {"kind": "claim_received", "date": "2026-01-01"},
            {"kind": "response_deadline", "date": "2026-12-31"},
        ], lang="es", today="2026-12-29")
        self.assertEqual(t["lang"], "es")
        self.assertEqual(t["next_action"]["kind"], "response_deadline")
        self.assertEqual(t["next_action"]["label"], "Fecha límite de respuesta")


if __name__ == "__main__":
    unittest.main()
