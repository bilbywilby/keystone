"""Dual-ledger claim/dispute graph (stdlib-only).

Links claim lines, EOBs, VoB records, and appeal packets by content-addressed
IDs (sha256). Append-only event ledger; mutable drafts are kept separate.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from .atomic_io import atomic_write_text

__all__ = ["content_id", "GraphLedger", "link_event"]


def _canon(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def content_id(record: Dict[str, Any]) -> str:
    """Content-addressed ID (sha256 of canonical record, excluding volatile fields)."""
    if not isinstance(record, dict):
        raise ValueError("record must be a dict")
    stable = {k: v for k, v in record.items() if k not in {"draft", "draft_notes", "updated_at"}}
    return hashlib.sha256(_canon(stable).encode("utf-8")).hexdigest()


def link_event(
    *,
    event_type: str,
    subject_type: str,
    subject: Dict[str, Any],
    related_ids: Optional[List[str]] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    if not isinstance(event_type, str) or not event_type:
        raise ValueError("event_type required")
    if not isinstance(subject_type, str) or not subject_type:
        raise ValueError("subject_type required")
    sid = content_id(subject)
    ev = {
        "schema_version": "1.0",
        "event_type": event_type,
        "subject_type": subject_type,
        "subject_id": sid,
        "subject_sha256": sid,
        "related_ids": list(related_ids or []),
        "metadata": metadata or {},
    }
    ev["event_id"] = hashlib.sha256(_canon(ev).encode("utf-8")).hexdigest()
    return ev


class GraphLedger:
    """Append-only JSONL graph ledger (content-addressed events)."""

    def __init__(self, path: Path):
        self.path = Path(path)

    def append(self, events: Iterable[Dict[str, Any]]) -> int:
        existing = self.path.read_text(encoding="utf-8") if self.path.exists() else ""
        lines = []
        for ev in events:
            if not isinstance(ev, dict) or "event_id" not in ev:
                raise ValueError("event must be a dict with event_id")
            lines.append(json.dumps(ev, sort_keys=True, separators=(",", ":"), ensure_ascii=False))
        atomic_write_text(self.path, existing + "".join(l + "\n" for l in lines), mode=0o600)
        return len(lines)

    def read_all(self) -> List[Dict[str, Any]]:
        if not self.path.exists():
            return []
        out = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                out.append(json.loads(line))
        return out
