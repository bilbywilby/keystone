import unittest

from wildcards.batch_intake import normalize_batch


class TestBatchIntake(unittest.TestCase):
    def test_single_object(self):
        res = normalize_batch(b'{"a":1}')
        items = res["items"]
        self.assertFalse(res["batch"])
        self.assertEqual(len(items), 1)
        self.assertTrue(items[0]["ok"])
        self.assertEqual(items[0]["claim"], {"a": 1})

    def test_array(self):
        res = normalize_batch(b'[{"a":1},{"b":2}]')
        items = res["items"]
        self.assertTrue(res["batch"])
        self.assertEqual(len(items), 2)
        self.assertTrue(all(i["ok"] for i in items))

    def test_ndjson_with_bad_line(self):
        res = normalize_batch(b'{"a":1}\nnot-json\n{"b":2}\n')
        items = res["items"]
        self.assertTrue(res["batch"])
        self.assertEqual(len(items), 3)
        self.assertTrue(items[0]["ok"])
        self.assertFalse(items[1]["ok"])
        self.assertTrue(items[2]["ok"])


if __name__ == "__main__":
    unittest.main()
