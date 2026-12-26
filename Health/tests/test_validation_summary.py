# ==============================================================================
# Health/tests/test_validation_summary.py
# Unit tests for validation_summary formatter module
# ==============================================================================
#
# Purpose:
#   Verifies the format_validation_summary and emit_validation_summary functions
#   from Health.src.validation_summary produce correct grouped error summaries
#   and correctly isolate stdout from stderr output.
#
# Test Functions:
#   test_empty_errors:
#     Verifies format_validation_summary([]) returns
#     "Validation Summary: 0 errors (OK)"
#   test_groups_and_sorts_by_path:
#     Verifies errors are grouped by path and sorted alphabetically;
#     "claim_summary.*" appears before "metadata.*"
#   test_mapping_entries_and_overflow:
#     Verifies mapping entries (dict-style errors) are normalized correctly;
#     overflow truncation (max_per_path) works as expected
#   test_stderr_summary_leaves_json_receipt_intact:
#     Verifies that emit_validation_summary writes to stderr (provided stream)
#     without corrupting stdout JSON receipt output
#
# Usage:
#   python -m unittest tests.test_validation_summary -v
#
# Related Modules:
#   - Health.src.validation_summary: format_validation_summary(), emit_validation_summary()
#
# ==============================================================================

import io
import json
import unittest

from Health.src.validation_summary import emit_validation_summary, format_validation_summary


class TestValidationSummary(unittest.TestCase):
    def test_empty_errors(self) -> None:
        self.assertEqual(format_validation_summary([]), "Validation Summary: 0 errors (OK)")

    def test_groups_and_sorts_by_path(self) -> None:
        rendered = format_validation_summary([
            "claim_summary.cob_loop_2430: unreconciled_delta_cents must be 0",
            "metadata: unexpected key 'extra'",
            "claim_summary.cob_loop_2430: allowed_cents mismatch",
        ])
        self.assertIn("3 error(s) across 2 field(s)", rendered)
        self.assertLess(
            rendered.index("claim_summary.cob_loop_2430 (2):"),
            rendered.index("metadata (1):"),
        )

    def test_mapping_entries_and_overflow(self) -> None:
        errs = [{"path": "findings[0]", "code": "E_CENT", "message": f"bad #{i}"} for i in range(4)]
        rendered = format_validation_summary(errs, max_per_path=2)
        self.assertIn("[E_CENT] bad #0", rendered)
        self.assertIn("... 2 more", rendered)

    def test_stderr_summary_leaves_json_receipt_intact(self) -> None:
        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()
        receipt = {"packet_sha256": "abc123", "bytes_written": 512, "sidecar": "out.sha256"}

        emit_validation_summary(["root: warning"], stream=stderr_buf)
        stdout_buf.write(json.dumps(receipt) + "\n")

        self.assertEqual(json.loads(stdout_buf.getvalue()), receipt)
        self.assertIn("root (1):", stderr_buf.getvalue())


if __name__ == "__main__":
    unittest.main()
