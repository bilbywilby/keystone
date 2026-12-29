import unittest

from wildcards.wc04_ocr_quarantine import quarantine_ocr_span
from wildcards.wc09_gatekeeper import lint_report_text


class AdversarialWildcardTests(unittest.TestCase):
    def test_ocr_quarantine_hostile_inputs(self):
        cases = [
            "\u202eEVIL\u202c",  # bidi override
            "A\u0301\u0302\u0303",  # combining chars
            "<table><tr><td rowspan='0'>x</td></tr>",  # hostile html fragment
            "x" * 20000,  # large input
            ("0" * 5000) + ("a" * 5000),
        ]
        for text in cases:
            out = quarantine_ocr_span(text, dpi=200, rotation_deg=0)
            self.assertIn('quarantined', out)
            self.assertIsInstance(out['quarantined'], bool)
            self.assertIn('reasons', out)

    def test_gatekeeper_hostile_strings(self):
        cases = [
            "normal factual text",
            "((((((((((((((((((a+)+)+)+)+)+)+)+)+)+)+)+)+)+)+)+)+)",
            "contact me at test@example.com and 555-555-5555",
            "SSN 123-45-6789",
        ]
        for text in cases:
            out = lint_report_text(text, cohort_size=10, min_k=5)
            self.assertIn('passed', out)
            self.assertIsInstance(out['passed'], bool)


if __name__ == '__main__':
    unittest.main()
