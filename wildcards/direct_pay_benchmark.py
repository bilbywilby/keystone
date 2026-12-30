"""Direct-pay bill benchmark (no-insurer): flag charges above posted/state benchmark (stdlib-only)."""
from __future__ import annotations

from typing import Any, Dict, List


def _as_cents(v: Any, field: str) -> int:
    # Accept common real-world aliases: int cents, or decimal/dollar strings.
    if isinstance(v, bool):
        raise TypeError(f"{field} must be int cents")
    if isinstance(v, int):
        if v < 0:
            raise ValueError(f"{field} must be non-negative")
        return v
    if isinstance(v, str) and v.strip():
        s = v.strip().replace("$", "").replace(",", "")
        try:
            # decimal dollar string like "12.34" => cents; integer string => cents
            if "." in s:
                from decimal import Decimal, ROUND_HALF_UP
                d = Decimal(s)
                if d < 0:
                    raise ValueError(f"{field} must be non-negative")
                return int((d * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
            if s.lstrip("-").isdigit():
                n = int(s)
                if n < 0:
                    raise ValueError(f"{field} must be non-negative")
                return n
        except ValueError:
            raise
        except Exception as exc:
            raise TypeError(f"{field} must be int cents or decimal string") from exc
    raise TypeError(f"{field} must be int cents")


def benchmark_bill_lines(lines: List[Dict[str, Any]], *, threshold_pct: int = 10, benchmark_source: str = "", benchmark_date: str = "") -> Dict[str, Any]:
    if isinstance(threshold_pct, bool) or not isinstance(threshold_pct, int) or threshold_pct < 0:
        raise TypeError("threshold_pct must be non-negative int")
    issues: List[Dict[str, Any]] = []
    out_lines: List[Dict[str, Any]] = []
    total_billed = 0
    total_benchmark = 0
    total_over = 0
    flagged = 0
    source_verified = bool(str(benchmark_source).strip()) and bool(str(benchmark_date).strip())
    for i, line in enumerate(lines or []):
        if not isinstance(line, dict):
            issues.append({"code":"INVALID_LINE","index":i}); continue
        lid = str(line.get("line_id") or f"line_{i+1}")
        billed_val = None
        billed_field = "billed_cents"
        for k in ("billed_cents", "charged_cents", "amount_cents", "charge_cents"):
            if k in line and line[k] is not None:
                billed_val = line[k]; billed_field = k; break
        billed = _as_cents(billed_val if billed_val is not None else 0, billed_field)
        # Dual-ceiling support: if posted_cash_cents/fmv_cents provided, use min as effective benchmark.
        posted = line.get("posted_cash_cents")
        fmv = line.get("fmv_cents")
        if posted is not None or fmv is not None:
            candidates = []
            if posted is not None:
                candidates.append(("posted_cash", _as_cents(posted, "posted_cash_cents")))
            if fmv is not None:
                candidates.append(("fmv", _as_cents(fmv, "fmv_cents")))
            # if benchmark_cents also provided, include it
            if line.get("benchmark_cents") is not None:
                candidates.append(("benchmark", _as_cents(line.get("benchmark_cents", 0), "benchmark_cents")))
            basis, benchmark = min(candidates, key=lambda x: x[1]) if candidates else ("benchmark", _as_cents(line.get("benchmark_cents", 0), "benchmark_cents"))
        else:
            bench_val = None
            bench_field = "benchmark_cents"
            for k in ("benchmark_cents", "cash_cents", "median_cents", "reference_cents", "allowed_cents", "posted_cash_cents"):
                if k in line and line[k] is not None:
                    bench_val = line[k]; bench_field = k; break
            benchmark = _as_cents(bench_val if bench_val is not None else 0, bench_field)
            basis = "benchmark"
        total_billed += billed
        total_benchmark += benchmark
        # over threshold: billed > benchmark * (100+threshold_pct)/100
        stale_days = line.get("anchor_stale_days")
        stale_days_i = None
        if stale_days is not None:
            if isinstance(stale_days, bool) or not isinstance(stale_days, int) or stale_days < 0:
                raise TypeError("anchor_stale_days must be non-negative int")
            stale_days_i = stale_days
        min_delta_cents = line.get("min_delta_cents", 0)
        if isinstance(min_delta_cents, bool) or not isinstance(min_delta_cents, int) or min_delta_cents < 0:
            raise TypeError("min_delta_cents must be non-negative int")
        over_threshold = benchmark > 0 and (billed * 100 > benchmark * (100 + threshold_pct)) and (billed - benchmark) >= min_delta_cents
        delta = billed - benchmark
        overage = delta if delta > 0 else 0
        if over_threshold:
            flagged += 1
            total_over += (billed - (benchmark * (100 + threshold_pct) // 100))
        confidence = "LOW"
        if source_verified and stale_days_i is not None:
            confidence = "HIGH" if stale_days_i <= 180 else ("MEDIUM" if stale_days_i <= 365 else "LOW")
        elif source_verified:
            confidence = "MEDIUM"
        out_lines.append({
            "line_id": lid,
            "code": line.get("code"),
            "billed_cents": billed,
            "benchmark_cents": benchmark,
            "benchmark_basis": basis,
            "delta_cents": delta,
            "overage_cents": overage,
            "over_threshold": over_threshold,
            "threshold_pct": threshold_pct,
            "min_delta_cents": min_delta_cents,
            "anchor_stale_days": stale_days_i,
            "confidence": confidence,
        })
    if not source_verified:
        issues.append({"code":"UNVERIFIED_BENCHMARK_SOURCE","field":"benchmark_source/benchmark_date"})
    summary = f"{flagged}/{len(out_lines)} line(s) flagged over {threshold_pct}% benchmark; total overage {total_over} cents."
    if not source_verified:
        summary += " Benchmark source/date unverified."
    return {
        "ok": len(issues) == 0,
        "source_verified": source_verified,
        "benchmark_source": benchmark_source,
        "benchmark_date": benchmark_date,
        "threshold_pct": threshold_pct,
        "line_count": len(out_lines),
        "flagged_count": flagged,
        "total_billed_cents": total_billed,
        "total_benchmark_cents": total_benchmark,
        "total_flagged_overage_cents": total_over,
        "summary": summary,
        "lines": out_lines,
        "issues": issues,
        "disclaimer": "Informational only, not legal or financial advice. Verify benchmark source/date and plan/hospital documents.",
    }
