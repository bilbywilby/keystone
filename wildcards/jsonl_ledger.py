"""Deterministic JSONL ledger serialization (stdlib-only, atomic)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable, List

from .atomic_io import atomic_write_text

__all__ = ["dumps_jsonl", "write_jsonl_ledger"]


def dumps_jsonl(entries: Iterable[dict]) -> str:
    """Serialize entries as deterministic JSONL (sorted keys, compact, LF)."""
    lines: List[str] = []
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError(f"JSONL entry must be a dict, got {type(entry)!r}")
        lines.append(json.dumps(entry, sort_keys=True, separators=(",", ":"), ensure_ascii=False))
    return ("\n".join(lines) + "\n") if lines else ""


def write_jsonl_ledger(path: Path, entries: Iterable[dict], mode: int = 0o600) -> Path:
    """Atomically write a deterministic JSONL ledger (0600 by default)."""
    payload = dumps_jsonl(entries)
    return atomic_write_text(Path(path), payload, mode=mode)
