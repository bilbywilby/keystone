"""Deterministic fault-injection harness helpers (stdlib-only).

Used in tests to simulate I/O faults without external deps.
"""
from __future__ import annotations

import os
from typing import Any, Callable, Dict, List

__all__ = ["FaultPlan", "faulty_open"]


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
