"""One-call direct-pay audit pack (benchmark + coding sanity + preflight + next steps)."""
from __future__ import annotations
from typing import Any, Dict, List
from .direct_pay_benchmark import benchmark_bill_lines
from .coding_overlay_check import check_coding_overlays
from .dispute_preflight_gate import run_dispute_preflight
from .case_next_steps import build_next_steps
from .cash_rate_snapshot_diff import diff_cash_rates


def build_direct_pay_audit_pack(*, claim_id: str = "", lines: List[Dict[str, Any]], benchmark_source: str = "", benchmark_date: str = "", threshold_pct: int = 10, text: str = "", cohort_size: int = 0, min_k: int = 11, lang: str = "en", posted_rates: List[Dict[str, Any]] | None = None, snapshot_source: str = "", snapshot_date: str = "") -> Dict[str, Any]:
    bench = benchmark_bill_lines(lines, threshold_pct=threshold_pct, benchmark_source=benchmark_source, benchmark_date=benchmark_date)
    coding = check_coding_overlays(lines)
    preflight = run_dispute_preflight(lines=lines, benchmark_source=benchmark_source, benchmark_date=benchmark_date, threshold_pct=threshold_pct, text=text, cohort_size=cohort_size, min_k=min_k)
    snapshot = diff_cash_rates(lines=lines, posted_rates=list(posted_rates or []), threshold_pct=threshold_pct, snapshot_source=snapshot_source, snapshot_date=snapshot_date) if posted_rates is not None else None
    next_steps = build_next_steps(lang=lang, blocked=not preflight.get("ready_to_compile"), unverified_term_ids=[], missing_evidence=not bench.get("source_verified"), expired_window=False, disclosure_blocked=not (preflight.get("disclosure") or {}).get("ok"))
    out = {
        "claim_id": claim_id,
        "ok": bool(preflight.get("ready_to_compile")) and bool(coding.get("ok")),
        "benchmark": bench,
        "coding_overlay": coding,
        "preflight": preflight,
        "next_steps": next_steps,
        "disclaimer": "Informational only, not legal or financial advice. Verify benchmarks, codes, dates, notices, and eligibility before disputing.",
    }
    if snapshot is not None:
        out["cash_rate_snapshot_diff"] = snapshot
    return out
