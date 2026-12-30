"""Deterministic local benchmark comparison for direct-pay bills (stdlib-only)."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List


def _cents(v: Any, field: str) -> int:
    if isinstance(v, bool):
        raise ValueError(f"{field} must not be boolean")
    if isinstance(v, int):
        return v
    if isinstance(v, str) and v.strip():
        s = v.strip()
        if "." in s:
            return int((Decimal(s) * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        return int(s)
    raise ValueError(f"{field} must be integer cents or decimal string")


def evaluate_state_rate_benchmark(
    *,
    billed_lines: List[Dict[str, Any]],
    benchmark_rows: List[Dict[str, Any]],
    band_pct: str = "110",
) -> Dict[str, Any]:
    band = (Decimal(str(band_pct)) / Decimal("100"))
    if band <= 0:
        raise ValueError("band_pct must be > 0")
    # index benchmark by (geo, code)
    bidx: Dict[tuple, Dict[str, Any]] = {}
    for row in benchmark_rows or []:
        geo = str(row.get("geo") or row.get("state") or row.get("rating_area") or "ANY").strip().upper()
        code = str(row.get("code") or row.get("cpt") or row.get("hcpcs") or "").strip().upper()
        if code:
            bidx[(geo, code)] = row
            bidx[("ANY", code)] = bidx.get(("ANY", code), row)

    findings = []
    total_over = 0
    for idx, line in enumerate(billed_lines or []):
        if not isinstance(line, dict):
            raise ValueError(f"billed_lines[{idx}] must be an object")
        code = str(line.get("code") or line.get("cpt") or line.get("hcpcs") or "").strip().upper()
        geo = str(line.get("geo") or line.get("state") or line.get("rating_area") or "ANY").strip().upper()
        billed = _cents(line.get("billed_cents", line.get("charged_cents", line.get("amount_cents", 0))), "billed_cents")
        ref = bidx.get((geo, code)) or bidx.get(("ANY", code))
        if not ref:
            findings.append({"index": idx, "code": code, "geo": geo, "billed_cents": billed, "status": "MISSING_BENCHMARK", "reason_codes": ["BENCHMARK_REFERENCE_MISSING"]})
            continue
        bench = _cents(ref.get("benchmark_cents", ref.get("median_cents", ref.get("cash_cents", 0))), "benchmark_cents")
        threshold = int((Decimal(bench) * band).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        over = max(0, billed - threshold)
        status = "OVER_BENCHMARK" if billed > threshold else "WITHIN_BENCHMARK"
        if over:
            total_over += over
        findings.append({
            "index": idx, "code": code, "geo": geo, "billed_cents": billed,
            "benchmark_cents": bench, "threshold_cents": threshold, "overage_cents": over,
            "status": status, "reason_codes": ["OVER_STATE_BENCHMARK_10PCT"] if over else ["WITHIN_BAND"],
            "source": ref.get("source"), "source_version": ref.get("source_version"),
        })
    return {
        "engine": "state_rate_benchmark",
        "band_pct": str(band_pct),
        "line_count": len(findings),
        "over_count": sum(1 for f in findings if f["status"] == "OVER_BENCHMARK"),
        "total_overage_cents": total_over,
        "findings": findings,
        "next_steps": ["Dispute over-benchmark lines with the benchmark source/version and request cash/posted-price justification."] if total_over else ["No over-benchmark lines detected from provided references."],
        "disclaimer": "Informational only. Verify benchmark source, geography, code/setting, and effective date before dispute.",
    }
