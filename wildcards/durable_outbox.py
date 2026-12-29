"""Durable outbox with idempotency keys, flock, and atomic compaction (stdlib-only)."""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional

from .atomic_io import atomic_write_text

__all__ = ["DurableOutbox", "DurableJsonlOutbox", "OutboxError", "OutboxConflictError", "OutboxLimitError", "ReplayStats"]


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
        if self.lock_path.is_symlink() or self.path.is_symlink():
            raise OSError(f"refusing symlink outbox/lock path: {self.path}")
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
        if self.path.is_symlink():
            raise OSError(f"refusing to read symlink outbox: {self.path}")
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
        if self.path.is_symlink():
            raise OSError(f"refusing to append to symlink outbox: {self.path}")
        line = json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"
        flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND
        nofollow = getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(str(self.path), flags | nofollow, 0o600)
        try:
            with os.fdopen(fd, "a", encoding="utf-8") as fh:
                fh.write(line)
                fh.flush()
                os.fsync(fh.fileno())
        except Exception:
            raise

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


class OutboxError(Exception):
    """Base error for durable outbox operations."""


class OutboxConflictError(OutboxError):
    """Raised when an idempotency_key is reused with a different payload hash."""


class OutboxLimitError(OutboxError):
    """Raised when input size or line constraints are exceeded."""


def _utc_now() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _canonical_sha256(payload: Any) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _fsync_dir(path: Path) -> None:
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(str(path), flags)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _open_no_symlink(path: Path, flags: int, mode: int = 0o600) -> int:
    nofollow = getattr(os, "O_NOFOLLOW", 0)
    return os.open(str(path), flags | nofollow, mode)


def _atomic_write_bytes(target: Path, data: bytes, mode: int = 0o600) -> None:
    parent = target.parent
    fd, tmp_name = tempfile.mkstemp(prefix=".outbox_tmp_", dir=str(parent))
    tmp_path = Path(tmp_name)
    try:
        os.fchmod(fd, mode)
        view = memoryview(data)
        written = 0
        while written < len(view):
            written += os.write(fd, view[written:])
        os.fsync(fd)
        os.close(fd)
        fd = -1
        os.replace(str(tmp_path), str(target))
        _fsync_dir(parent)
    finally:
        if fd >= 0:
            try:
                os.close(fd)
            except OSError:
                pass
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


class ReplayStats:
    def __init__(self, processed: int, acked: int, failed: int, skipped_acked: int):
        self.processed = processed
        self.acked = acked
        self.failed = failed
        self.skipped_acked = skipped_acked

    def __repr__(self) -> str:
        return f"ReplayStats(processed={self.processed}, acked={self.acked}, failed={self.failed}, skipped_acked={self.skipped_acked})"


class DurableJsonlOutbox:
    """Robust append-only JSONL outbox (O_NOFOLLOW, flock, atomic compaction, replay)."""

    def __init__(self, root_dir: Path, *, max_line_bytes: int = 262_144, max_attempts: int = 5) -> None:
        self.root_dir = Path(root_dir)
        self.max_line_bytes = max_line_bytes
        self.max_attempts = max_attempts
        self.root_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.chmod(self.root_dir, 0o700)
        self.ledger_path = self.root_dir / "outbox.jsonl"
        self.lock_path = self.root_dir / "outbox.lock"
        self.quarantine_path = self.root_dir / "quarantine.jsonl"
        for p in (self.ledger_path, self.lock_path, self.quarantine_path):
            if p.is_symlink():
                raise OutboxError(f"Refusing symlink target: {p}")
            if not p.exists():
                fd = _open_no_symlink(p, os.O_CREAT | os.O_WRONLY, 0o600)
                os.close(fd)
            os.chmod(p, 0o600)

    @contextmanager
    def _locked(self) -> Iterator[int]:
        fd = _open_no_symlink(self.lock_path, os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield fd
        finally:
            try:
                fcntl.flock(fd, fcntl.LOCK_UN)
            finally:
                os.close(fd)

    def _load_state_unlocked(self) -> tuple[dict[str, dict[str, Any]], int, list[dict[str, Any]]]:
        records: dict[str, dict[str, Any]] = {}
        quarantined: list[dict[str, Any]] = []
        max_seq = 0
        raw_bytes = self.ledger_path.read_bytes()
        for idx, line in enumerate(raw_bytes.splitlines(), start=1):
            if not line.strip():
                continue
            if len(line) > self.max_line_bytes:
                quarantined.append({"line": idx, "reason": "MAX_LINE_BYTES", "bytes": len(line)})
                continue
            try:
                obj = json.loads(line.decode("utf-8"))
                key = obj["idempotency_key"]
                seq = int(obj["seq"])
                payload_sha = obj["payload_sha256"]
            except Exception as exc:
                quarantined.append({"line": idx, "reason": "CORRUPT_RECORD", "error": str(exc)})
                continue
            if seq > max_seq:
                max_seq = seq
            existing = records.get(key)
            if existing is not None and existing["payload_sha256"] != payload_sha:
                quarantined.append({"line": idx, "reason": "PAYLOAD_CONFLICT", "idempotency_key": key})
                continue
            records[key] = obj
        return records, max_seq, quarantined

    def _append_record_unlocked(self, record: dict[str, Any]) -> None:
        encoded = (json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")
        if len(encoded) > self.max_line_bytes:
            raise OutboxLimitError(f"Record exceeds max_line_bytes ({len(encoded)} > {self.max_line_bytes})")
        fd = _open_no_symlink(self.ledger_path, os.O_WRONLY | os.O_APPEND, 0o600)
        try:
            view = memoryview(encoded)
            written = 0
            while written < len(view):
                written += os.write(fd, view[written:])
            os.fsync(fd)
        finally:
            os.close(fd)
        _fsync_dir(self.root_dir)

    def _append_quarantine_unlocked(self, entry: dict[str, Any]) -> None:
        entry = {**entry, "recorded_at": _utc_now()}
        encoded = (json.dumps(entry, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")
        fd = _open_no_symlink(self.quarantine_path, os.O_WRONLY | os.O_APPEND, 0o600)
        try:
            os.write(fd, encoded)
            os.fsync(fd)
        finally:
            os.close(fd)

    def enqueue(self, idempotency_key: str, payload: dict[str, Any]) -> dict[str, Any]:
        payload_sha = _canonical_sha256(payload)
        with self._locked():
            records, max_seq, _ = self._load_state_unlocked()
            existing = records.get(idempotency_key)
            if existing is not None:
                if existing["payload_sha256"] == payload_sha:
                    return existing
                self._append_quarantine_unlocked({
                    "reason": "IDEMPOTENCY_CONFLICT",
                    "idempotency_key": idempotency_key,
                    "expected_sha256": existing["payload_sha256"],
                    "actual_sha256": payload_sha,
                })
                raise OutboxConflictError(f"Conflicting payload for idempotency_key={idempotency_key}")
            now = _utc_now()
            record = {
                "seq": max_seq + 1,
                "idempotency_key": idempotency_key,
                "state": "PENDING",
                "attempts": 0,
                "payload_sha256": payload_sha,
                "payload": payload,
                "created_at": now,
                "updated_at": now,
            }
            self._append_record_unlocked(record)
            return record

    def ack(self, idempotency_key: str) -> dict[str, Any]:
        with self._locked():
            records, _, _ = self._load_state_unlocked()
            current = records.get(idempotency_key)
            if current is None:
                raise KeyError(f"Unknown idempotency_key={idempotency_key}")
            if current["state"] == "ACKED":
                return current
            updated = {**current, "state": "ACKED", "updated_at": _utc_now()}
            self._append_record_unlocked(updated)
            return updated

    def compact(self, *, drop_acked: bool = True) -> dict[str, int]:
        with self._locked():
            records, _, quarantined = self._load_state_unlocked()
            kept = [rec for rec in records.values() if not (drop_acked and rec["state"] == "ACKED")]
            kept.sort(key=lambda r: (r["idempotency_key"], int(r["seq"])))
            lines = [json.dumps(rec, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n" for rec in kept]
            _atomic_write_bytes(self.ledger_path, "".join(lines).encode("utf-8"), mode=0o600)
            for q in quarantined:
                self._append_quarantine_unlocked(q)
            return {"kept": len(kept), "quarantined": len(quarantined)}

    def replay_pending(self, handler: Callable[[dict[str, Any]], bool], *, limit: int | None = None) -> ReplayStats:
        with self._locked():
            records, _, _ = self._load_state_unlocked()
            ordered = sorted(records.values(), key=lambda r: (r["idempotency_key"], int(r["seq"])))
            processed = acked = failed = skipped_acked = 0
            for rec in ordered:
                if rec["state"] == "ACKED":
                    skipped_acked += 1
                    continue
                if rec["state"] == "DEAD":
                    continue
                if limit is not None and processed >= limit:
                    break
                processed += 1
                attempts = int(rec["attempts"]) + 1
                try:
                    ok = bool(handler(dict(rec)))
                except Exception:
                    ok = False
                now = _utc_now()
                if ok:
                    updated = {**rec, "attempts": attempts, "state": "ACKED", "updated_at": now}
                    acked += 1
                else:
                    next_state = "DEAD" if attempts >= self.max_attempts else "PENDING"
                    updated = {**rec, "attempts": attempts, "state": next_state, "updated_at": now}
                    failed += 1
                self._append_record_unlocked(updated)
            return ReplayStats(processed=processed, acked=acked, failed=failed, skipped_acked=skipped_acked)

    def pending_keys(self) -> list[str]:
        with self._locked():
            records, _, _ = self._load_state_unlocked()
            ordered = sorted(records.values(), key=lambda r: (r["idempotency_key"], int(r["seq"])))
            return [r["idempotency_key"] for r in ordered if r["state"] == "PENDING"]
