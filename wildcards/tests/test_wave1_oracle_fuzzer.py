import unittest
from decimal import Decimal

from wildcards import claim_fuzzer, rate_pack_oracle
from wildcards.claim_audit import safe_audit_claim
from wildcards.intake_bounds import validate_claim_schema


class TestWave1OracleFuzzer(unittest.TestCase):
    def test_rate_pack_diff_flags_missing_and_outliers(self):
        prior = {
            "pack_id": "mpfs-2026q1", "version": "1", "effective_date": "2026-01-01",
            "source_uri": "local://mpfs", "sha256": rate_pack_oracle._sha256({"99213": "100.00", "99214": "150.00"}),
            "metadata": {"provenance": "VERIFIED"}, "rates": {"99213": "100.00", "99214": "150.00"},
        }
        incoming = {
            "pack_id": "mpfs-2026q2", "version": "2", "effective_date": "2026-04-01",
            "source_uri": "local://mpfs", "sha256": rate_pack_oracle._sha256({"99213": "140.00", "99215": "200.00"}),
            "metadata": {"provenance": "VERIFIED"}, "rates": {"99213": "140.00", "99215": "200.00"},
        }
        report = rate_pack_oracle.diff_rate_pack(prior, incoming, max_jump_pct="10", verified_mode=True)
        self.assertFalse(report["ok"])
        self.assertEqual(report["removed"], ["99214"])
        self.assertEqual(report["added"], ["99215"])
        self.assertEqual(len(report["outliers"]), 1)
        self.assertEqual(report["outliers"][0]["code"], "99213")

        with self.assertRaises(ValueError):
            bad = dict(incoming)
            bad["sha256"] = "0" * 64
            rate_pack_oracle.diff_rate_pack(prior, bad, verified_mode=True)

    def test_adversarial_cases_never_crash(self):
        cases = claim_fuzzer.adversarial_cases()
        self.assertGreaterEqual(len(cases), 10)
        for case in cases:
            inp = case["input"]
            # schema validator must not crash
            try:
                result = validate_claim_schema(inp)
                self.assertIsInstance(result, tuple)
            except Exception as exc:
                self.fail(f"validate_claim_schema crashed on {case['name']}: {exc}")
            # safe audit must not crash
            report = safe_audit_claim(inp)
            self.assertIsInstance(report, dict)
            self.assertIn("flags", report)
            self.assertIn("review_required", report)
            if case.get("expect") == "INVALID_SCHEMA" and isinstance(inp, dict):
                # either schema rejects or safe audit flags; both acceptable as fail-closed
                ok, _reason = validate_claim_schema(inp)
                self.assertFalse(ok)


if __name__ == "__main__":
    unittest.main()
