import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from wildcards.durable_outbox import DurableOutbox
from wildcards.packet_compiler import compile_packet


class TestMoreWriterFaults(unittest.TestCase):
    def test_outbox_refuses_symlink_target(self):
        with tempfile.TemporaryDirectory() as td:
            real = Path(td) / "real.jsonl"
            real.write_text("", encoding="utf-8")
            link = Path(td) / "outbox.jsonl"
            os.symlink(real, link)
            ob = DurableOutbox(link)
            with self.assertRaises(OSError):
                ob.append("k1", {"a": 1})
            self.assertEqual(real.read_text(encoding="utf-8"), "")

    def test_outbox_replace_failure_preserves_state(self):
        with tempfile.TemporaryDirectory() as td:
            ob = DurableOutbox(Path(td) / "outbox.jsonl")
            ob.append("k1", {"a": 1})
            before = ob.path.read_bytes()
            with mock.patch("wildcards.atomic_io.os.replace", side_effect=OSError("boom")):
                # compaction uses atomic_write_text; force compaction by calling internal path via append? no
                # simulate by direct atomic_write_text failure during compaction path
                try:
                    ob.compact()
                except OSError:
                    pass
            self.assertEqual(ob.path.read_bytes(), before)

    def test_packet_compiler_replace_failure_leaves_no_partial_manifest(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "pkt"
            with mock.patch("wildcards.atomic_io.os.replace", side_effect=OSError("boom")):
                with self.assertRaises(OSError):
                    compile_packet(out, case_id="C1", summary={"a": 1}, findings=[], exhibits=[], citations=[])
            # either no manifest or no partial temp files
            leftovers = [p.name for p in out.iterdir()] if out.exists() else []
            self.assertFalse(any(name.endswith('.tmp') for name in leftovers))


if __name__ == "__main__":
    unittest.main()
