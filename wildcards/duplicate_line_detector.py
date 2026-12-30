"""Deterministic duplicate/overlap line detector for itemized bills (stdlib-only).

Informational only. Flags exact/likely duplicate lines and impossible unit counts
based on provided bill data; does not assert fraud.
"""
from __future__ import annotations

from typing import Any, Dict, List


def _to_int(v: Any, field: str) -> int:
    if isinstance(v, bool) or not isinstance(v, int):
        raise ValueError(f"{field} must be int")
    return v


def detect_duplicate_lines(*, lines: List[Dict[str, Any]], max_units: int = 24) -> Dict[str, Any]:
    if isinstance(max_units, bool) or not isinstance(max_units, int) or max_units < 1:
        raise ValueError("max_units must be int >= 1")
    issues: List[Dict[str, Any]] = []
    seen: Dict[tuple, str] = {}
    for i, line in enumerate(lines or []):
        if not isinstance(line, dict):
            issues.append({"code": "INVALID_LINE", "index": i})
            continue
        lid = str(line.get("line_id") or f"line_{i+1}")
        code = str(line.get("code") or "").strip().upper()
        dos = str(line.get("date_of_service") or "").strip()
        units = line.get("units")
        billed = line.get("billed_cents")
        if units is not None:
            try:
                u = _to_int(units, "units")
            except Exception:
                issues.append({"code": "INVALID_UNITS", "line_id": lid})
                u = None
            if u is not None and u < 0:
                issues.append({"code": "NEGATIVE_UNITS", "line_id": lid})
            if u is not None and u > max_units:
                issues.append({"code": "SUSPICIOUS_UNITS", "line_id": lid, "units": u, "max_units": max_units})
        if billed is not None:
            try:
                b = _to_int(billed, "billed_cents")
                if b < 0:
                    issues.append({"code": "INVALID_CENTS", "line_id": lid})
            except Exception:
                issues.append({"code": "INVALID_CENTS", "line_id": lid})
        key = (code, dos, str(units), str(billed), str(line.get("modifiers") or ""))
        if code and dos:
            if key in seen:
                issues.append({"code": "DUPLICATE_LINE", "line_id": lid, "duplicate_of": seen[key], "key": {"code": code, "date_of_service": dos}})
            else:
                seen[key] = lid
    dup_count = sum(1 for x in issues if x.get("code") == "DUPLICATE_LINE")
    return {
        "ok": len(issues) == 0,
        "issue_count": len(issues),
        "duplicate_count": dup_count,
        "issues": issues,
        "next_step": "review_flagged_lines" if issues else "no_duplicate_lines_detected",
        "disclaimer": "Informational only; duplicates/units flags require human review against source records.",
    }
