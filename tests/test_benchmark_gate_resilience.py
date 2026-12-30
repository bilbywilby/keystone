import unittest
from wildcards.cash_price_benchmark_gate import evaluate_cash_price_benchmark_gate


class TestBenchmarkGateResilience(unittest.TestCase):
    def test_cash_cents_and_median_cents_precedence(self):
        out = evaluate_cash_price_benchmark_gate(
            billed_lines=[{"code": "99213", "billed_cents": 999900, "cash_price": "$999.90", "cash_cents": 11000}],
            benchmark_rows=[{"code": "99213", "median_price": "$500.00", "median_cents": 10000}],
        )
        f = out["findings"][0]
        self.assertEqual(f["billed_source"], "cash_cents")
        self.assertEqual(f["benchmark_source"], "median_cents")
        self.assertEqual(f["billed_cents"], 11000)
        self.assertEqual(f["benchmark_cents"], 10000)
        self.assertEqual(f["status"], "WITHIN_BENCHMARK")
        self.assertEqual(f["ratio_pct"], "110.00")

    def test_legacy_billed_cents_fallback(self):
        out = evaluate_cash_price_benchmark_gate(
            billed_lines=[{"code": "99213", "billed_cents": 11001}],
            benchmark_rows=[{"code": "99213", "median_cents": 10000}],
        )
        f = out["findings"][0]
        self.assertEqual(f["billed_source"], "billed_cents")
        self.assertEqual(f["status"], "OVER_BENCHMARK")

    def test_dollar_string_aliases(self):
        out = evaluate_cash_price_benchmark_gate(
            billed_lines=[{"code": "99213", "cash_price": "$145.50"}],
            benchmark_rows=[{"code": "99213", "median_price": "120.25"}],
        )
        f = out["findings"][0]
        self.assertEqual(f["billed_cents"], 14550)
        self.assertEqual(f["benchmark_cents"], 12025)

    def test_rejects_bool_float_malformed(self):
        with self.assertRaises(ValueError):
            evaluate_cash_price_benchmark_gate(billed_lines=[{"code":"x","billed_cents": True}], benchmark_rows=[{"code":"x","median_cents":1}])
        with self.assertRaises(ValueError):
            evaluate_cash_price_benchmark_gate(billed_lines=[{"code":"x","billed_cents": 145.5}], benchmark_rows=[{"code":"x","median_cents":1}])
        with self.assertRaises(ValueError):
            evaluate_cash_price_benchmark_gate(billed_lines=[{"code":"x","billed_cents": "nope"}], benchmark_rows=[{"code":"x","median_cents":1}])
        # non-integer cent field
        with self.assertRaises(ValueError):
            evaluate_cash_price_benchmark_gate(billed_lines=[{"code":"x","cash_cents": "145.5"}], benchmark_rows=[{"code":"x","median_cents":1}])

    def test_poisoned_shadowed_alias_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_cash_price_benchmark_gate(
                billed_lines=[{"code":"x","cash_cents": 10000, "billed_cents": 105.5}],
                benchmark_rows=[{"code":"x","median_cents": 10000}],
            )

    def test_missing_benchmark_demands_itemized_bill(self):
        out = evaluate_cash_price_benchmark_gate(billed_lines=[{"code":"99213","billed_cents":20000}], benchmark_rows=[])
        self.assertEqual(out["gate_status"], "ITEMIZED_BILL_DEMAND")
        self.assertEqual(out["missing_benchmark_count"], 1)


if __name__ == "__main__":
    unittest.main()
