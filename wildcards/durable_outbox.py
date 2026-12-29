"""Durable outbox with idempotency keys, flock, and atomic compaction (stdlib-only)."""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

from .atomic_io import atomic_write_text

__all__ = ["DurableOutbox"]


def _canon(payload: Dict[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _digest(payload: Dict[str, Any]) -> str:
    return hashlib.sha256(_canon(payload).encode("utf-8")).hexdigest()


class DurableOutbox:
    """Append-only JSONL outbox keyed by idempotency_key.

    File format: one JSON object per line.
    Compaction rewrites atomically (temp+fsync+replace, 0600) under exclusive flock.
    """

    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock_path = Path(str(self.path) + ".lock")

    @contextmanager
    def _locked(self) -> Iterator[None]:
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(str(self.lock_path), os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            try:
                fcntl.flock(fd, fcntl.LOCK_UN)
            finally:
                os.close(fd)

    def _read_rows(self) -> List[Dict[str, Any]]:
        if not self.path.exists():
            return []
        rows: List[Dict[str, Any]] = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            obj = json.loads(line)
            if isinstance(obj, dict):
                rows.append(obj)
        return rows

    def _append_row(self, row: Dict[str, Any]) -> None:
        line = json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(line)
            fh.flush()
            os.fsync(fh.fileno())

    def append(self, idempotency_key: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Append payload if new. Returns receipt with status: ACCEPTED|DUPLICATE|CONFLICT."""
        if not isinstance(idempotency_key, str) or not idempotency_key:
            raise ValueError("idempotency_key must be a non-empty string")
        if not isinstance(payload, dict):
            raise ValueError("payload must be a dict")
        digest = _digest(payload)
        with self._locked():
            rows = self._read_rows()
            for row in rows:
                if row.get("idempotency_key") == idempotency_key:
                    existing = str(row.get("sha256", ""))
                    status = "DUPLICATE" if existing == digest else "CONFLICT"
                    receipt = {
                        "status": status,
                        "idempotency_key": idempotency_key,
                        "sha256": digest,
                        "existing_sha256": existing,
                    }
                    self._append_row({"type": "receipt", **receipt})
                    return receipt
            row = {
                "type": "entry",
                "status": "pending",
                "idempotency_key": idempotency_key,
                "sha256": digest,
                "payload": payload,
            }
            self._append_row(row)
            return {"status": "ACCEPTED", "idempotency_key": idempotency_key, "sha256": digest}

    def mark_acked(self, idempotency_key: str) -> None:
        with self._locked():
            rows = self._read_rows()
            found = False
            for row in rows:
                if row.get("type") == "entry" and row.get("idempotency_key") == idempotency_key:
                    row["status"] = "acked"
                    found = True
            if not found:
                raise KeyError(f"unknown idempotency_key: {idempotency_key}")
            self._rewrite(rows)

    def compact(self) -> Dict[str, Any]:
        """Atomically compact to latest entry per idempotency_key plus conflict receipts."""
        with self._locked():
            rows = self._read_rows()
            entries: Dict[str, Dict[str, Any]] = {}
            conflicts: List[Dict[str, Any]] = []
            for row in rows:
                if row.get("type") == "entry":
                    key = str(row.get("idempotency_key"))
                    entries[key] = row
                elif row.get("type") == "receipt" and row.get("status") == "CONFLICT":
                    conflicts.append(row)
            compacted = list(entries.values()) + conflicts
            self._rewrite(compacted)
            return {"entries": len(entries), "conflicts": len(conflicts)}

    def _rewrite(self, rows: List[Dict[str, Any]]) -> None:
        text = "".join(json.dumps(r, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n" for r in rows)
        atomic_write_text(self.path, text, mode=0o600)

    def pending(self) -> List[Dict[str, Any]]:
        with self._locked():
            return [r for r in self._read_rows() if r.get("type") == "entry" and r.get("status") == "pending"]
