import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from wildcards.hash_chain import append_chained_jsonl, verify_chain_file
from wildcards.intake_bounds import quarantine_record


class TestLedgerAtomicFaults(unittest.TestCase):
    def test_replace_failure_preserves_existing_ledger(self):
        with tempfile.TemporaryDirectory() as td:
            ledger = Path(td) / "ledger.jsonl"
            append_chained_jsonl(ledger, [{"event": "a"}])
            before = ledger.read_bytes()
            real_replace = os.replace

            def boom(src, dst):
                raise OSError("injected replace failure")

            with mock.patch("wildcards.atomic_io.os.replace", side_effect=boom):
                with self.assertRaises(OSError):
                    append_chained_jsonl(ledger, [{"event": "b"}])
            self.assertEqual(ledger.read_bytes(), before)
            ok, code, _ = verify_chain_file(ledger)
            self.assertTrue(ok)
            self.assertEqual(code, "OK")

    def test_fsync_failure_does_not_corrupt_existing_ledger(self):
        with tempfile.TemporaryDirectory() as td:
            ledger = Path(td) / "ledger.jsonl"
            append_chained_jsonl(ledger, [{"event": "a"}])
            before = ledger.read_bytes()
            real_fsync = os.fsync

            def bad_fsync(fd):
                raise OSError("injected fsync failure")

            with mock.patch("wildcards.atomic_io.os.fsync", side_effect=bad_fsync):
                with self.assertRaises(OSError):
                    append_chained_jsonl(ledger, [{"event": "b"}])
            self.assertEqual(ledger.read_bytes(), before)
            ok, _, _ = verify_chain_file(ledger)
            self.assertTrue(ok)

    def test_no_temp_files_left_after_replace_failure(self):
        with tempfile.TemporaryDirectory() as td:
            ledger = Path(td) / "ledger.jsonl"
            append_chained_jsonl(ledger, [{"event": "a"}])
            with mock.patch("wildcards.atomic_io.os.replace", side_effect=OSError("boom")):
                with self.assertRaises(OSError):
                    append_chained_jsonl(ledger, [{"event": "b"}])
            leftovers = [p for p in Path(td).iterdir() if p.name not in ("ledger.jsonl", "ledger.jsonl.lock")]
            self.assertEqual(leftovers, [])


class TestQuarantineIsolation(unittest.TestCase):
    def test_quarantine_does_not_mutate_ledger(self):
        with tempfile.TemporaryDirectory() as td:
            ledger = Path(td) / "ledger.jsonl"
            q = Path(td) / "quarantine.jsonl"
            append_chained_jsonl(ledger, [{"event": "ok"}])
            before = ledger.read_bytes()
            rec = quarantine_record(q, reason_code="INVALID_INPUT", raw_bytes=b"\xff\xfe bad")
            self.assertEqual(rec["reason_code"], "INVALID_INPUT")
            self.assertEqual(rec["byte_len"], 6)
            self.assertEqual(rec["sha256"], hashlib.sha256(b"\xff\xfe bad").hexdigest())
            self.assertEqual(ledger.read_bytes(), before)
            ok, _, _ = verify_chain_file(ledger)
            self.assertTrue(ok)

    def test_quarantine_appends_records_atomically(self):
        with tempfile.TemporaryDirectory() as td:
            q = Path(td) / "q.jsonl"
            quarantine_record(q, reason_code="A", raw_bytes=b"one")
            quarantine_record(q, reason_code="B", raw_bytes=b"two")
            lines = q.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 2)
            self.assertEqual(json.loads(lines[0])["reason_code"], "A")
            self.assertEqual(json.loads(lines[1])["reason_code"], "B")


class TestChainIntegrity(unittest.TestCase):
    def test_existing_bad_tail_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            ledger = Path(td) / "ledger.jsonl"
            ledger.write_text('{"no_hash":true}\n', encoding="utf-8")
            with self.assertRaises(ValueError):
                append_chained_jsonl(ledger, [{"event": "x"}])

    def test_committed_prefix_verifies_after_failed_append(self):
        with tempfile.TemporaryDirectory() as td:
            ledger = Path(td) / "ledger.jsonl"
            append_chained_jsonl(ledger, [{"event": "a"}])
            append_chained_jsonl(ledger, [{"event": "b"}])
            before = ledger.read_bytes()
            with mock.patch("wildcards.atomic_io.os.replace", side_effect=OSError("boom")):
                with self.assertRaises(OSError):
                    append_chained_jsonl(ledger, [{"event": "c"}])
            self.assertEqual(ledger.read_bytes(), before)
            ok, code, _ = verify_chain_file(ledger)
            self.assertTrue(ok)
            self.assertEqual(code, "OK")
            # committed prefix has 2 lines
            self.assertEqual(len(before.decode("utf-8").splitlines()), 2)



class TestSymlinkRefusal(unittest.TestCase):
    def test_atomic_write_refuses_symlink_target(self):
        with tempfile.TemporaryDirectory() as td:
            real = Path(td) / "real.txt"
            real.write_text("ok", encoding="utf-8")
            link = Path(td) / "link.txt"
            os.symlink(real, link)
            with self.assertRaises(OSError):
                append_chained_jsonl(link, [{"event": "x"}])
            self.assertEqual(real.read_text(encoding="utf-8"), "ok")


if __name__ == "__main__":
    unittest.main()
