import sys
import unittest
from pathlib import Path

health_dir = Path(__file__).resolve().parents[1]
repository_dir = health_dir.parent
sys.path.insert(0, str(health_dir))
if str(repository_dir) not in sys.path:
    sys.path.insert(0, str(repository_dir))

from src.direct_pay_billing import (
    BenchmarkPrice,
    BenchmarkSource,
    BillLine,
    DirectPayError,
    benchmark_applies,
    compile_direct_pay_dispute,
    direct_pay_packet_fingerprint,
    find_line_variance,
)


class TestDirectPayBilling(unittest.TestCase):
    def setUp(self):
        self.source = BenchmarkSource(
            source_id="PA-HOSPITAL-PRICE-2026",
            source_name="Pennsylvania hospital posted price",
            source_url="https://example.gov/posted-prices.csv",
            capture_sha256="a" * 64,
            effective_start="2026-01-01",
            effective_end="2026-12-31",
        )
        self.line = BillLine(
            line_id="L1",
            service_date="2026-06-01",
            hospital_id="HOSP-01",
            cpt_hcpcs="99285",
            modifier="",
            description="Emergency department visit",
            units=1,
            quantity=1,
            billed_cents=13000,
        )
        self.benchmark = BenchmarkPrice(
            source=self.source,
            hospital_id="HOSP-01",
            cpt_hcpcs="99285",
            modifier="",
            reference_cents=10000,
            context="Emergency department, published gross charge",
        )

    def test_plus_ten_percent_threshold_is_median_reference_plus_threshold(self):
        result = find_line_variance(self.line, [self.benchmark])
        self.assertEqual(result.status, "REVIEW_VARIANCE")
        self.assertEqual(result.reference_cents, 10000)
        self.assertEqual(result.threshold_cents, 11000)
        self.assertEqual(result.excess_cents, 2000)
        self.assertEqual(result.variance_pct, 30.0)

    def test_within_plus_ten_percent_is_not_review_variance(self):
        line = BillLine(
            line_id="L2", service_date="2026-06-01", hospital_id="HOSP-01",
            cpt_hcpcs="99285", modifier="", description="ED", units=1,
            quantity=1, billed_cents=11000,
        )
        self.assertEqual(find_line_variance(line, [self.benchmark]).status, "WITHIN_BENCHMARK")

    def test_missing_context_match_is_no_match_not_a_legal_finding(self):
        result = find_line_variance(self.line, [BenchmarkPrice(
            source=self.source, hospital_id="OTHER-HOSPITAL", cpt_hcpcs="99285",
            modifier="", reference_cents=10000, context="posted gross charge",
        )])
        self.assertEqual(result.status, "NO_MATCH")

    def test_out_of_window_benchmark_is_excluded(self):
        line = BillLine(
            line_id="L3", service_date="2027-01-01", hospital_id="HOSP-01",
            cpt_hcpcs="99285", modifier="", description="ED", units=1,
            quantity=1, billed_cents=13000,
        )
        self.assertFalse(benchmark_applies(self.source, line.service_date))
        self.assertEqual(find_line_variance(line, [self.benchmark]).status, "NO_MATCH")

    def test_duplicate_benchmark_sources_use_median_reference(self):
        second = BenchmarkPrice(
            source=BenchmarkSource(
                source_id="PA-MEDIAN-2026", source_name="State median",
                source_url="https://example.gov/state-median.json",
                capture_sha256="b" * 64, effective_start="2026-01-01",
            ),
            hospital_id="HOSP-01", cpt_hcpcs="99285", modifier="",
            reference_cents=12000, context="Matched CPT and modifier",
        )
        result = find_line_variance(self.line, [self.benchmark, second])
        self.assertEqual(result.reference_cents, 11000)

    def test_invalid_negative_money_and_placeholder_code_fail_closed(self):
        with self.assertRaises(DirectPayError):
            BillLine(
                line_id="L4", service_date="2026-06-01", hospital_id="HOSP-01",
                cpt_hcpcs="N/A", modifier="", description="ED", units=1,
                quantity=1, billed_cents=100,
            ).validate()
        with self.assertRaises(DirectPayError):
            BillLine(
                line_id="L5", service_date="2026-06-01", hospital_id="HOSP-01",
                cpt_hcpcs="99285", modifier="", description="ED", units=1,
                quantity=1, billed_cents=-1,
            ).validate()

    def test_dispute_packet_is_neutral_and_deterministic(self):
        finding = find_line_variance(self.line, [self.benchmark])
        draft = compile_direct_pay_dispute(
            "Carter Example", "ACCOUNT-123", "Example Hospital", "2026-06-10", [finding]
        )
        self.assertIn("not a legal conclusion", draft)
        self.assertIn("$130.00", draft)
        self.assertIn("$100.00", draft)
        payload = {"account":"ACCOUNT-123", "finding": finding.__dict__}
        self.assertEqual(direct_pay_packet_fingerprint(payload), direct_pay_packet_fingerprint(payload))


if __name__ == "__main__":
    unittest.main()
