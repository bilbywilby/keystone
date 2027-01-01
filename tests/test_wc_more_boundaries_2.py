import unittest

from wildcards.wc04_ocr_quarantine import quarantine_ocr_span
from wildcards.wc07_fap_preflight import evaluate_fap_eligibility
from wildcards.wc10_replay_harness import run_golden_replay


class WcOcrQuarantineTests(unittest.TestCase):
    def test_flags_low_dpi_rotation_and_bidi(self):
        out = quarantine_ocr_span("Total\u202e 100", dpi=150, rotation_deg=13)
        self.assertTrue(out["quarantined"])
        self.assertIn("bidi_control_detected", out["reasons"])
        self.assertIn("low_dpi", out["reasons"])
        self.assertIn("skewed_rotation", out["reasons"])
        self.assertNotIn("\u202e", out["sanitized_text"])

    def test_clean_text_passes(self):
        out = quarantine_ocr_span("Total $180.00", dpi=300, rotation_deg=0)
        self.assertFalse(out["quarantined"])
        self.assertEqual(out["reasons"], [])


class WcFapPreflightTests(unittest.TestCase):
    def test_eligible_and_eca_incomplete_recommends_hold(self):
        out = evaluate_fap_eligibility(2500, 4000, eca_complete=False)
        self.assertTrue(out["fap_eligible"])
        self.assertTrue(out["billing_hold_recommended"])
        self.assertEqual(out["packet_forms"][0], "KH-IDX")

    def test_not_eligible_no_hold(self):
        out = evaluate_fap_eligibility(5000, 4000, eca_complete=False)
        self.assertFalse(out["fap_eligible"])
        self.assertFalse(out["billing_hold_recommended"])


class WcReplayHarnessTests(unittest.TestCase):
    def test_golden_replay_all_ok(self):
        out = run_golden_replay()
        self.assertTrue(all(out.values()), out)


if __name__ == "__main__":
    unittest.main()
