import os
import tempfile
import unittest
from pathlib import Path

from wildcards.atomic_io import atomic_write_text
from wildcards.fault_harness import FaultPlan


class TestFaultInjectionAtomic(unittest.TestCase):
    def test_atomic_write_preserves_old_on_replace_failure(self):
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "x.txt"
            atomic_write_text(target, "old\n")
            plan = FaultPlan({"replace": [OSError("injected replace failure")]})
            real_replace = os.replace

            def bad_replace(src, dst):
                plan.maybe_fail("replace")
                return real_replace(src, dst)

            orig = os.replace
            os.replace = bad_replace  # type: ignore[assignment]
            try:
                with self.assertRaises(OSError):
                    atomic_write_text(target, "new\n")
            finally:
                os.replace = orig  # type: ignore[assignment]
            self.assertEqual(target.read_text(encoding="utf-8"), "old\n")


if __name__ == "__main__":
    unittest.main()
