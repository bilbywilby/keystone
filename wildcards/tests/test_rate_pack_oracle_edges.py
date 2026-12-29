import unittest
from decimal import Decimal

from wildcards import rate_pack_oracle


def _pack(rates, *, pack_id="P1", version="1", effective_date="2026-01-01", source_uri="local://p", provenance="VERIFIED", sha=None):
    return {
        "pack_id": pack_id,
        "version": version,
        "effective_date": effective_date,
        "source_uri": source_uri,
        "sha256": sha or rate_pack_oracle._sha256(rates),
        "metadata": {"provenance": provenance},
        "rates": dict(rates),
    }


class TestRatePackOracleEdges(unittest.TestCase):
    def test_missing_required_provenance_fails_closed_in_verified_mode(self):
        prior = _pack({"99213": "100.00"})
        for field in ("pack_id", "version", "effective_date", "source_uri", "sha256"):
            incoming = _pack({"99213": "102.00"})
            incoming[field] = ""
            with self.assertRaises(ValueError):
                rate_pack_oracle.diff_rate_pack(prior, incoming, verified_mode=True)

    def test_sha256_mismatch_fails_closed_in_verified_mode(self):
        prior = _pack({"99213": "100.00"})
        tampered = _pack({"99213": "105.00"}, sha="0" * 64)
        with self.assertRaises(ValueError):
            rate_pack_oracle.diff_rate_pack(prior, tampered, verified_mode=True)

    def test_decimal_threshold_boundary_exact_vs_exceeded(self):
        prior = _pack({"99214": "100.00"})
        at_threshold = _pack({"99214": "110.00"})
        over = _pack({"99214": "110.01"})
        res_exact = rate_pack_oracle.diff_rate_pack(prior, at_threshold, verified_mode=True, max_jump_pct="10")
        res_over = rate_pack_oracle.diff_rate_pack(prior, over, verified_mode=True, max_jump_pct="10")
        self.assertTrue(res_exact["ok"])   # 10% is not > 10%
        self.assertFalse(res_over["ok"])

    def test_zero_baseline_division_safety(self):
        prior = _pack({"A0000": "0.00", "99213": "100.00"})
        incoming = _pack({"A0000": "25.00", "99213": "100.00"})
        result = rate_pack_oracle.diff_rate_pack(prior, incoming, verified_mode=True)
        self.assertIsNotNone(result)
        self.assertFalse(result["ok"])  # zero baseline change is treated as outlier

    def test_large_pack_deterministic(self):
        n = 5000
        prior_rates = {f"C{i:05d}": f"{100 + (i % 50)}.00" for i in range(n)}
        incoming_rates = dict(prior_rates)
        for i in range(100):
            incoming_rates.pop(f"C{i:05d}", None)
        for i in range(n, n + 100):
            incoming_rates[f"C{i:05d}"] = "150.00"
        incoming_rates["C00100"] = "999.00"
        prior = _pack(prior_rates, pack_id="PA_LARGE_0")
        incoming = _pack(incoming_rates, pack_id="PA_LARGE_1")
        r1 = rate_pack_oracle.diff_rate_pack(prior, incoming, verified_mode=True, max_jump_pct="25")
        r2 = rate_pack_oracle.diff_rate_pack(prior, incoming, verified_mode=True, max_jump_pct="25")
        self.assertEqual(r1, r2)
        self.assertEqual(len(r1["removed"]), 100)
        self.assertEqual(len(r1["added"]), 100)


if __name__ == "__main__":
    unittest.main()
