"""Fail-closed direct-pay dispute preflight gate (informational)."""
from __future__ import annotations
from typing import Any, Dict, List
from .direct_pay_benchmark import benchmark_bill_lines
from .disclosure_preflight import preflight_disclosure


def run_dispute_preflight(*, lines: List[Dict[str, Any]], benchmark_source: str = "", benchmark_date: str = "", threshold_pct: int = 10, text: str = "", cohort_size: int = 0, min_k: int = 11) -> Dict[str, Any]:
    bench = benchmark_bill_lines(lines, threshold_pct=threshold_pct, benchmark_source=benchmark_source, benchmark_date=benchmark_date)
    disclosure = preflight_disclosure(text=text, cohort_size=cohort_size, min_k=min_k)
    issues = list(bench.get("issues") or [])
    if not disclosure.get("ok"):
        issues.append({"code":"DISCLOSURE_BLOCK","details":disclosure.get("issues")})
    ready = bool(bench.get("ok")) and bool(disclosure.get("ok")) and int(bench.get("flagged_count",0)) > 0
    return {
        "ok": ready,
        "ready_to_compile": ready,
        "benchmark": bench,
        "disclosure": disclosure,
        "issues": issues,
        "next_step": "compile_dispute_packet" if ready else "collect_missing_benchmark_or_fix_disclosure",
        "disclaimer": "Informational only, not legal or financial advice. Verify benchmarks, notices, and eligibility before disputing.",
    }
