import unittest

from wildcards.mutation_fuzzer import run_mutation_smoke


class MutationFuzzerTests(unittest.TestCase):
    def test_mutation_smoke_no_unhandled_exceptions(self):
        out = run_mutation_smoke(seed=1337, cases_per_action=4)
        self.assertTrue(out["ok"], out["failures"])
        self.assertGreater(out["total_cases"], 10)


if __name__ == "__main__":
    unittest.main()
