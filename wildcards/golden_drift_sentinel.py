"""#W1: Golden-vector drift sentinel with expected-vs-actual diff report."""
from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List

def _canon(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _hash(value: Any) -> str:
    return hashlib.sha256(_canon(value).encode("utf-8")).hexdigest()


def _diff(expected: Any, actual: Any, path: str = "$") -> List[Dict[str, Any]]:
    diffs: List[Dict[str, Any]] = []
    if type(expected) != type(actual):
        return [{"path": path, "expected": expected, "actual": actual}]
    if isinstance(expected, dict):
        keys = sorted(set(expected.keys()) | set(actual.keys()))
        for k in keys:
            p = f"{path}.{k}"
            if k not in expected:
                diffs.append({"path": p, "expected": None, "actual": actual[k], "kind": "extra"})
            elif k not in actual:
                diffs.append({"path": p, "expected": expected[k], "actual": None, "kind": "missing"})
            else:
                diffs.extend(_diff(expected[k], actual[k], p))
    elif isinstance(expected, list):
        if expected != actual:
            diffs.append({"path": path, "expected": expected, "actual": actual, "kind": "list_mismatch"})
    else:
        if expected != actual:
            diffs.append({"path": path, "expected": expected, "actual": actual})
    return diffs


def evaluate_vectors(vectors: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Run vectors through wc_api.dispatch and return pass/fail + drift diffs."""
    from .wc_api import dispatch
    results = []
    passed = 0
    for idx, vec in enumerate(vectors or []):
        action = str((vec or {}).get("action") or "")
        payload = (vec or {}).get("payload") or {}
        expect = (vec or {}).get("expect") or {}
        try:
            out = dispatch(action, payload)
            actual = out.get("result")
        except Exception as e:
            actual = {"__error__": str(e)}
        diffs = _diff(expect, {k: actual.get(k) for k in expect.keys()} if isinstance(actual, dict) else actual)
        ok = len(diffs) == 0
        if ok:
            passed += 1
        results.append({
            "index": idx,
            "action": action,
            "ok": ok,
            "expected_hash": _hash(expect),
            "actual_hash": _hash(actual),
            "diffs": diffs,
        })
    return {
        "schema_version": "1.0",
        "total": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "ok": passed == len(results),
        "results": results,
    }
