# ==============================================================================
# Health/src/validation_summary.py
# Zero-dependency human-readable formatter for CLI validation errors
# ==============================================================================
#
# Purpose:
#   Formats validation error lists into grouped, human-readable summaries
#   for stderr output, keeping stdout reserved for JSON receipts.
#
# Usage:
#   From Python:
#       from Health.src.validation_summary import format_validation_summary, emit_validation_summary
#       summary = format_validation_summary(errors)
#       emit_validation_summary(errors, stream=sys.stderr)  # prints to stderr
#
# Output Format:
#   Validation Summary: N error(s) across M field(s)
#     - path (N):
#       * message1
#       * message2
#       * ... N more  (if overflow)
#
# ==============================================================================

from __future__ import annotations

import sys
from typing import Any, Iterable, Mapping, TextIO


def _normalize_entry(entry: Any) -> tuple[str, str]:
    """Return (path, message) for string or mapping error entries."""
    if isinstance(entry, Mapping):
        path = str(entry.get("path", "root") or "root")
        code = entry.get("code")
        message = str(entry.get("message", "") or "")
        if code:
            message = f"[{code}] {message}" if message else f"[{code}]"
        return path, message

    text = str(entry)
    # Common format: "path: message"
    if ": " in text:
        path, message = text.split(": ", 1)
        return path or "root", message
    return "root", text


def format_validation_summary(errors: Iterable[Any], *, max_per_path: int = 20) -> str:
    """Format validation errors as a grouped human-readable summary."""
    items = list(errors)
    if not items:
        return "Validation Summary: 0 errors (OK)"

    groups: dict[str, list[str]] = {}
    for entry in items:
        path, message = _normalize_entry(entry)
        groups.setdefault(path, []).append(message)

    total = len(items)
    field_count = len(groups)
    lines: list[str] = [f"Validation Summary: {total} error(s) across {field_count} field(s)"]
    for path in sorted(groups):
        msgs = groups[path]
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
    max_per_path: int = 20,
) -> str:
    """Write formatted validation summary to stream (default stderr) and return it."""
    rendered = format_validation_summary(errors, max_per_path=max_per_path)
    out = sys.stderr if stream is None else stream
    out.write(rendered + "\n")
    return rendered
