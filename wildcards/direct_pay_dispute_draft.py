"""Build a direct-pay dispute draft summary from benchmark results (stdlib-only, informational)."""
from __future__ import annotations
from typing import Any, Dict, List
from .direct_pay_benchmark import benchmark_bill_lines
from .case_next_steps import build_next_steps


def build_direct_pay_dispute_draft(*, claim_id: str = "", lines: List[Dict[str, Any]], threshold_pct: int = 10, benchmark_source: str = "", benchmark_date: str = "", lang: str = "en") -> Dict[str, Any]:
    bench = benchmark_bill_lines(lines, threshold_pct=threshold_pct, benchmark_source=benchmark_source, benchmark_date=benchmark_date)
    flagged = [l for l in bench.get("lines", []) if l.get("over_threshold")]
    missing_evidence = not bench.get("source_verified")
    next_steps = build_next_steps(lang=lang, blocked=bool(flagged) and missing_evidence, unverified_term_ids=[], missing_evidence=missing_evidence, expired_window=False, disclosure_blocked=False)
    # Skeleton only; user must attach evidence/citations.
    letter_skeleton = {
        "claim_id": claim_id,
        "billed_cents": bench.get("total_billed_cents"),
        "lines": [
            {
                "term_id": f"LINE-{l['line_id']}",
                "claim_id": claim_id,
                "status": "UNVERIFIED_CONTRACT_TERM" if missing_evidence else "VERIFIED",
                "amount_cents": int(l.get("overage_cents", 0)),
                "citation": "" if missing_evidence else f"Benchmark: {benchmark_source} ({benchmark_date})",
                "description": f"Over benchmark by {l.get('delta_cents',0)} cents (code {l.get('code')})",
            }
            for l in flagged
        ],
    }
    return {
        "ok": bench.get("ok", False),
        "benchmark": bench,
        "flagged_lines": flagged,
        "next_steps": next_steps,
        "dispute_letter_compose_skeleton": letter_skeleton,
        "disclaimer": "Informational only, not legal or financial advice. Verify benchmark and hospital documents before sending any dispute.",
    }
