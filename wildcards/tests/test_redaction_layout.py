import unittest

from wildcards.redaction_gate import gate_layout_blocks


class TestRedactionLayout(unittest.TestCase):
    def test_ok_blocks(self):
        r = gate_layout_blocks([{"text": "Amount due 10.00", "confidence": 0.99, "bbox": [0, 0, 10, 10]}])
        self.assertTrue(r["ok"])

    def test_quarantines_low_confidence_and_pii(self):
        r = gate_layout_blocks([
            {"text": "SSN 123-45-6789", "confidence": 0.99, "bbox": [0, 0, 1, 1]},
            {"text": "unclear", "confidence": 0.2, "bbox": [0, 0, 1, 1]},
        ], min_confidence=0.85)
        self.assertFalse(r["ok"])
        self.assertIn("RESIDUAL_PII", r["reasons"])
        self.assertIn("LOW_CONFIDENCE", r["reasons"])


if __name__ == "__main__":
    unittest.main()
