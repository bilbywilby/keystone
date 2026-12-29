"""Lease-backed multi-worker coordinator (stdlib-only).

Bounded claims with fencing tokens. Append-only JSONL state guarded by flock.
Stale workers are rejected by fencing token check.
"""
from __future__ import annotations

import fcntl
import json
import os
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

from .atomic_io import atomic_write_text

__all__ = ["LeaseCoordinator"]


class LeaseCoordinator:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.lock_path = Path(str(self.path) + ".lock")
        self.path.parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def _locked(self) -> Iterator[None]:
        fd = os.open(str(self.lock_path), os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            try:
                fcntl.flock(fd, fcntl.LOCK_UN)
            finally:
                os.close(fd)

    def _load(self) -> Dict[str, Any]:
        if not self.path.exists():
            return {"fencing_token": 0, "leases": {}}
        return json.loads(self.path.read_text(encoding="utf-8"))

    def _save(self, state: Dict[str, Any]) -> None:
        atomic_write_text(self.path, json.dumps(state, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n", mode=0o600)

    def claim(self, item_key: str, worker_id: str, *, ttl_seconds: int = 300, now: Optional[float] = None) -> Dict[str, Any]:
        now = time.time() if now is None else now
        with self._locked():
            state = self._load()
            leases = state.setdefault("leases", {})
            cur = leases.get(item_key)
            if cur and cur.get("state") == "LEASED" and float(cur.get("expires_at", 0)) > now and cur.get("worker_id") != worker_id:
                return {"ok": False, "reason": "LEASED_BY_OTHER", "lease": cur}
            state["fencing_token"] = int(state.get("fencing_token", 0)) + 1
            lease = {
                "item_key": item_key,
                "worker_id": worker_id,
                "state": "LEASED",
                "fencing_token": state["fencing_token"],
                "leased_at": now,
                "expires_at": now + ttl_seconds,
            }
            leases[item_key] = lease
            self._save(state)
            return {"ok": True, "lease": lease}

    def ack(self, item_key: str, worker_id: str, fencing_token: int, *, now: Optional[float] = None) -> Dict[str, Any]:
        now = time.time() if now is None else now
        with self._locked():
            state = self._load()
            cur = (state.get("leases") or {}).get(item_key)
            if not cur:
                return {"ok": False, "reason": "NOT_FOUND"}
            if cur.get("worker_id") != worker_id or int(cur.get("fencing_token")) != int(fencing_token):
                return {"ok": False, "reason": "FENCING_MISMATCH", "lease": cur}
            if float(cur.get("expires_at", 0)) <= now:
                cur["state"] = "EXPIRED"
                self._save(state)
                return {"ok": False, "reason": "LEASE_EXPIRED", "lease": cur}
            cur["state"] = "ACKED"
            cur["acked_at"] = now
            self._save(state)
            return {"ok": True, "lease": cur}

    def reclaim_expired(self, *, now: Optional[float] = None) -> List[str]:
        now = time.time() if now is None else now
        with self._locked():
            state = self._load()
            reclaimed = []
            for key, cur in (state.get("leases") or {}).items():
                if cur.get("state") == "LEASED" and float(cur.get("expires_at", 0)) <= now:
                    cur["state"] = "EXPIRED"
                    reclaimed.append(key)
            if reclaimed:
                self._save(state)
            return sorted(reclaimed)
