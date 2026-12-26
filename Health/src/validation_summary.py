# ==============================================================================
# Health/src/validation_summary.py
# Zero-dependency human-readable formatter for CLI validation errors
# ------------------------------------------------------------------------------
# Purpose:
#   Formats validation error lists into grouped, human-readable summaries for
#   stderr output, keeping stdout reserved for JSON receipts.
#
# Public API:
#   format_validation_summary(errors, max_per_path=10) -> str
#   emit_validation_summary(errors, stream=None, max_per_path=10) -> str
#
# Accepted error shapes:
#   - str: "path: message" or plain message (path defaults to "root")
#   - dict: {"path": "...", "message": "...", "code": "..."} (code optional)
#
# Output format:
#   Validation Summary: N error(s) across M field(s)
#     - <path> (K):
#       * <message>
#       * ... N more
#   Empty: "Validation Summary: 0 errors (OK)"
#
# Stream isolation:
#   emit_validation_summary() writes to stderr by default (or provided stream)
#   and returns the rendered text. It never writes to stdout.
#
# Run / verify:
#   python3 -m unittest Health.tests.test_validation_summary -v
#   PYTHONPATH="Health:Health/src" python3 -m unittest discover -s Health/tests -p "test_*.py"
# ==============================================================================

from __future__ import annotations

import sys
from typing import Any, Iterable, TextIO


def _normalize_entry(entry: Any) -> tuple[str, str]:
    """Return (path, message) for a string or mapping error entry."""
    if isinstance(entry, dict):
        path = str(entry.get("path") or "root")
        code = entry.get("code")
        message = str(entry.get("message") or entry.get("msg") or entry)
        if code:
            message = f"[{code}] {message}"
        return path, message

    text = str(entry)
    if ": " in text:
        path, message = text.split(": ", 1)
        path = path.strip() or "root"
        message = message.strip() or text
        return path, message
    return "root", text


def format_validation_summary(errors: Iterable[Any], *, max_per_path: int = 10) -> str:
    """Format validation errors as a grouped human-readable summary."""
    items = list(errors)
    if not items:
        return "Validation Summary: 0 errors (OK)"

    grouped: dict[str, list[str]] = {}
    for entry in items:
        path, message = _normalize_entry(entry)
        grouped.setdefault(path, []).append(message)

    total = len(items)
    field_count = len(grouped)
    lines: list[str] = [f"Validation Summary: {total} error(s) across {field_count} field(s)"]
    for path in sorted(grouped):
        msgs = grouped[path]
        lines.append(f"  - {path} ({len(msgs)}):")
        shown = msgs[: max(0, max_per_path)]
        for msg in shown:
            lines.append(f"    * {msg}")
        remaining = len(msgs) - len(shown)
        if remaining > 0:
            lines.append(f"    * ... {remaining} more")
    return "\n".join(lines)


def emit_validation_summary(
    errors: Iterable[Any],
    *,
    stream: TextIO | None = None,
    max_per_path: int = 10,
) -> str:
    """Render summary and write it to stream (default: stderr). Returns the text."""
    rendered = format_validation_summary(errors, max_per_path=max_per_path)
    out = sys.stderr if stream is None else stream
    out.write(rendered + "\n")
    return rendered


# Backward/alternate name (some tools expect this).
def format_validation_errors(errors: Iterable[Any], *, max_per_path: int = 10) -> str:
    """Alias for format_validation_summary (compatibility)."""
    return format_validation_summary(errors, max_per_path=max_per_path)
