import unittest

from wildcards.batch_intake import normalize_batch


class TestBatchNormalization(unittest.TestCase):
    def test_legacy_claims_wrapper(self):
        res = normalize_batch(b'{"claims":[{"a":1}]}')
        self.assertTrue(res["batch"])
        self.assertEqual(res["items"][0]["source_locator"], "claims[0]")

    def test_unsupported_top_level_scalar(self):
        res = normalize_batch(b'"hello"')
        self.assertTrue(res["batch"])
        self.assertEqual(res["items"][0]["error"], "UNSUPPORTED_TOP_LEVEL_TYPE")

    def test_max_records(self):
        res = normalize_batch(b'[{"a":1},{"b":2}]', max_records=1)
        self.assertEqual(res["items"][-1]["error"], "RECORD_LIMIT_EXCEEDED")

    def test_empty(self):
        res = normalize_batch(b'   ')
        self.assertEqual(res["items"][0]["error"], "EMPTY_INPUT")


if __name__ == "__main__":
    unittest.main()
