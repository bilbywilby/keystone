import json
import tempfile
import unittest
from pathlib import Path

from wildcards.wc_api import dispatch, SUPPORTED_ACTIONS
from wildcards.action_registry import ACTION_METADATA
from wildcards.mrf_file_loader import load_mrf_rows, MrfLoadError


class TestMrfFileLoader(unittest.TestCase):
    def test_action_registered(self):
        self.assertIn("mrf_snapshot_index_file", SUPPORTED_ACTIONS)
        self.assertIn("mrf_snapshot_index_file", ACTION_METADATA)

    def test_load_json_rows_and_index_file(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "mrf.json"
            p.write_text(json.dumps({
                "rows": [
                    {"npi":"1234567890","code":"99213","cash_cents":10000,"published_at":"2026-01-01","snapshot_sha256":"abc"},
                    {"npi":"1234567890","code":"99214","cash_cents":0,"published_at":"2020-01-01"},
                    "bad-row",
                ]
            }), encoding="utf-8")
            loaded = load_mrf_rows(p)
            self.assertEqual(loaded["format"], "json")
            self.assertEqual(len(loaded["rows"]), 3)
            self.assertEqual(len(loaded["snapshot_sha256"]), 64)

            out = dispatch("mrf_snapshot_index_file", {"path": str(p), "as_of": "2026-12-30"})["result"]
            self.assertEqual(out["accepted_count"], 1)
            self.assertEqual(out["quarantined_count"], 2)
            self.assertEqual(out["source_format"], "json")
            self.assertEqual(out["source_sha256"], loaded["snapshot_sha256"])

    def test_load_csv(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "mrf.csv"
            p.write_text("npi,code,cash_cents,published_at,snapshot_sha256\n1234567890,99213,10000,2026-01-01,abc\n", encoding="utf-8")
            loaded = load_mrf_rows(p)
            self.assertEqual(loaded["format"], "csv")
            self.assertEqual(loaded["rows"][0]["code"], "99213")

    def test_invalid_json_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad.json"
            p.write_text("{nope", encoding="utf-8")
            with self.assertRaises(MrfLoadError):
                load_mrf_rows(p)


if __name__ == "__main__":
    unittest.main()
