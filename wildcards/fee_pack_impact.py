"""#W5: Before/after fee-pack impact report for claim lines."""
from __future__ import annotations

from typing import Any, Dict, List

from .cost_variance import analyze_amounts
from .wc01_fee_diff import FeeRow, diff_fee_pack


def compute_fee_pack_impact(lines: List[Dict[str, Any]], previous: List[Dict[str, Any]], current: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compute deterministic cents impact using changed fee codes."""
    prev_rows = [FeeRow(**r) for r in previous]
    curr_rows = [FeeRow(**r) for r in current]
    diff = diff_fee_pack(prev_rows, curr_rows)
    delta_by_code = {c["code"]: int(c["delta_cents"]) for c in diff.get("changed", [])}
    line_impacts = []
    total_delta = 0
    for line in lines or []:
        code = str(line.get("code") or line.get("cpt") or "")
        units = int(line.get("units", 1))
        delta = delta_by_code.get(code, 0) * units
        total_delta += delta
        line_impacts.append({"code": code, "units": units, "delta_cents": delta, "affected": delta != 0})
    totals = {
        "billed_cents": sum(int(l.get("billed_cents", 0)) for l in lines or []),
        "allowed_cents": sum(int(l.get("allowed_cents", 0)) for l in lines or []),
        "paid_cents": sum(int(l.get("paid_cents", 0)) for l in lines or []),
    }
    variance = analyze_amounts(totals["billed_cents"], totals["allowed_cents"], totals["paid_cents"], expected_allowed_cents=max(0, totals["allowed_cents"] - total_delta))
    return {
        "schema_version": "1.0",
        "diff": diff,
        "line_impacts": line_impacts,
        "total_delta_cents": total_delta,
        "variance": variance,
    }
