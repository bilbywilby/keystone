import unittest

from wildcards.shadow_eob_reprice import build_shadow_eob, reprice_line


class TestShadowEobReprice(unittest.TestCase):
    def test_cascade_selects_highest_priority_and_flags_over_10_pct(self):
        out = build_shadow_eob(
            [
                {
                    "line_id": "L1",
                    "code": "99214",
                    "units": 2,
                    "billed_total_cents": 30000,
                    "benchmarks": {
                        "STATE_MEDIAN": 18000,
                        "MRF_CASH": 15000,
                        "MPFS_OPPS": 13000,
                    },
                }
            ],
            threshold_bps=1000,
        )
        line = out["lines"][0]
        self.assertEqual(line["variance_basis"], "MPFS_OPPS")
        self.assertEqual(line["benchmark_total_cents"], 26000)
        self.assertEqual(line["allowed_ceiling_cents"], 28600)
        self.assertEqual(line["excess_over_benchmark_cents"], 4000)
        self.assertEqual(line["excess_over_ceiling_cents"], 1400)
        self.assertEqual(line["status_code"], "OVER_THRESHOLD_FLAG")
        self.assertEqual(out["summary"]["flagged_count"], 1)

    def test_within_threshold_at_exact_boundary(self):
        line = reprice_line(
            {
                "line_id": "L2",
                "code": "71046",
                "units": 1,
                "billed_total_cents": 11000,
                "benchmarks": {"STATE_MEDIAN": 10000},
            },
            threshold_bps=1000,
        )
        self.assertEqual(line["allowed_ceiling_cents"], 11000)
        self.assertEqual(line["excess_over_ceiling_cents"], 0)
        self.assertEqual(line["status_code"], "WITHIN_THRESHOLD")

    def test_no_benchmark_returns_non_flagged_status(self):
        line = reprice_line(
            {
                "line_id": "L3",
                "code": "99999",
                "units": 1,
                "billed_total_cents": 50000,
                "benchmarks": {},
            }
        )
        self.assertEqual(line["status_code"], "NO_BENCHMARK")
        self.assertIsNone(line["variance_basis"])

    def test_rejects_bool_and_float_money_and_units(self):
        bad_cases = [
            {"billed_total_cents": True},
            {"billed_total_cents": 100.0},
            {"units": True},
            {"units": 1.0},
            {"units": 0},
            {"benchmarks": {"MPFS_OPPS": True}},
            {"benchmarks": {"MPFS_OPPS": 120.5}},
            {"benchmarks": {"MPFS_OPPS": 0}},
        ]
        for override in bad_cases:
            base = {
                "line_id": "LX",
                "code": "99213",
                "units": 1,
                "billed_total_cents": 15000,
                "benchmarks": {"MPFS_OPPS": 10000},
            }
            base.update(override)
            with self.assertRaises(ValueError):
                reprice_line(base)

    def test_rejects_unknown_basis_and_empty_lines(self):
        with self.assertRaises(ValueError):
            reprice_line(
                {
                    "line_id": "L4",
                    "code": "99213",
                    "units": 1,
                    "billed_total_cents": 10000,
                    "benchmarks": {"UNKNOWN_BASIS": 9000},
                }
            )
        with self.assertRaises(ValueError):
            build_shadow_eob([])


if __name__ == "__main__":
    unittest.main()
