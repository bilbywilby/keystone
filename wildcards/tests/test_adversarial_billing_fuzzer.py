import unittest
from wildcards.adversarial_billing_fuzzer import ALL_COUNTIES, generate_corpus, summarize_corpus
from wildcards.wc_api import dispatch


class AdversarialBillingFuzzerTests(unittest.TestCase):
    def test_covers_all_67_counties_and_9_ras(self):
        cases = generate_corpus(seed=42, count=200)
        summary = summarize_corpus(cases)
        self.assertEqual(summary["count"], 200)
        self.assertEqual(summary["rating_area_count"], 9)
        self.assertTrue(summary["all_67_counties_covered"])
        self.assertEqual(len(ALL_COUNTIES), 67)
        # deterministic
        cases2 = generate_corpus(seed=42, count=200)
        self.assertEqual(cases, cases2)

    def test_mutations_present(self):
        cases = generate_corpus(seed=7, count=67)
        summary = summarize_corpus(cases)
        self.assertIn("duplicate_line", summary["mutation_counts"])
        self.assertIn("oon_emergency_surprise_bill", summary["mutation_counts"])
        self.assertIn("crossed_deductible", summary["mutation_counts"])

    def test_wc_api_dispatch(self):
        res = dispatch("adversarial_billing_fuzzer", {"seed": 42, "count": 80})["result"]
        self.assertEqual(res["summary"]["count"], 80)
        self.assertNotIn("cases", res)
        res2 = dispatch("adversarial_billing_fuzzer", {"seed": 42, "count": 10, "include_cases": True})["result"]
        self.assertEqual(len(res2["cases"]), 10)


if __name__ == "__main__":
    unittest.main()
