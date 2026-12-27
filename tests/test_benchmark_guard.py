import unittest

from Health.src.benchmark_guard import BenchmarkFactors, BenchmarkMetadata, BenchmarkSource, synthetic_benchmark


class BenchmarkGuardTests(unittest.TestCase):
    def test_synthetic_benchmark_is_explicitly_marked(self) -> None:
        b = synthetic_benchmark(2026, "0" * 64)
        self.assertFalse(b.is_verified())
        self.assertEqual(b.metadata.source, BenchmarkSource.SYNTHETIC_BENCHMARK)
        self.assertEqual(b.metadata.effective_year, 2026)

    def test_from_dict_round_trip(self) -> None:
        b = synthetic_benchmark(2027, "a" * 64)
        d = {
            "in_network": b.in_network,
            "out_network": b.out_network,
            "metadata": {"source": b.metadata.source.value, "effective_year": b.metadata.effective_year, "sha256": b.metadata.sha256},
        }
        b2 = BenchmarkFactors.from_dict(d)
        self.assertEqual(b2.in_network, 0.85)
        self.assertEqual(b2.out_network, 0.65)
        self.assertFalse(b2.is_verified())

    def test_invalid_source_rejected(self) -> None:
        with self.assertRaises(ValueError):
            BenchmarkMetadata.from_dict({"source": "NOPE", "effective_year": 2026, "sha256": "0" * 64})


if __name__ == "__main__":
    unittest.main()
