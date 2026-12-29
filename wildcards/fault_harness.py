"""Deterministic fault-injection harness helpers (stdlib-only).

Used in tests to simulate I/O faults without external deps.
"""
from __future__ import annotations

import os
from typing import Any, Callable, Dict, List

__all__ = ["FaultPlan", "faulty_open", "FaultyFS"]


class FaultPlan:
    """Deterministic fault schedule by operation name."""

    def __init__(self, failures: Dict[str, List[Exception]] | None = None):
        self.failures = {k: list(v) for k, v in (failures or {}).items()}
        self.calls: List[str] = []

    def maybe_fail(self, op: str) -> None:
        self.calls.append(op)
        q = self.failures.get(op)
        if q:
            exc = q.pop(0)
            if exc is not None:
                raise exc

    def wrap(self, op: str, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        self.maybe_fail(op)
        return fn(*args, **kwargs)


def faulty_open(plan: FaultPlan, real_open: Callable[..., Any], op_name: str = "open"):
    def _open(*args: Any, **kwargs: Any):
        plan.maybe_fail(op_name)
        return real_open(*args, **kwargs)
    return _open


class FaultyFS:
    """Small virtualized POSIX-fault wrapper for deterministic tests.

    Wraps selected os/path operations; raises from FaultPlan on named ops.
    """
    def __init__(self, plan: FaultPlan):
        self.plan = plan

    def replace(self, src, dst):
        self.plan.maybe_fail("replace")
        return os.replace(src, dst)

    def fsync(self, fd):
        self.plan.maybe_fail("fsync")
        return os.fsync(fd)

    def write(self, fd, data):
        self.plan.maybe_fail("write")
        return os.write(fd, data)

    def open(self, path, flags, mode=0o777):
        self.plan.maybe_fail("open")
        return os.open(path, flags, mode)

    def read_file(self, path: str, *args, **kwargs):
        self.plan.maybe_fail("read")
        with open(path, *args, **kwargs) as f:
            return f.read()
