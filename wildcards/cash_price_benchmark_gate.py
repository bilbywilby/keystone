"""Cash-price vs benchmark gate (degrades to itemized-bill demand when no valid rate)."""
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
        if s.lstrip("-").isdigit():
            return int(s)
    raise ValueError(f"{field} must be integer cents or decimal string")


def evaluate_cash_price_benchmark_gate(
    *,
    billed_lines: List[Dict[str, Any]],
    benchmark_rows: List[Dict[str, Any]] | None = None,
    threshold_pct: str = "110",
) -> Dict[str, Any]:
    pct = Decimal(str(threshold_pct))
    if pct <= 0:
        raise ValueError("threshold_pct must be > 0")
    mult = pct / Decimal("100")
    bidx: Dict[tuple, Dict[str, Any]] = {}
    for row in (benchmark_rows or []):
        if not isinstance(row, dict):
            continue
        code = str(row.get("code") or row.get("cpt") or row.get("hcpcs") or "").strip().upper()
        geo = str(row.get("geo") or row.get("state") or "ANY").strip().upper()
        if code:
            bidx[(geo, code)] = row
            bidx.setdefault(("ANY", code), row)

    findings = []
    missing = 0
    over = 0
    total_over = 0
    for idx, line in enumerate(billed_lines or []):
        if not isinstance(line, dict):
            raise ValueError(f"billed_lines[{idx}] must be an object")
        code = str(line.get("code") or line.get("cpt") or line.get("hcpcs") or "").strip().upper()
        geo = str(line.get("geo") or line.get("state") or "ANY").strip().upper()
        billed = _cents(line.get("billed_cents", line.get("charged_cents", line.get("amount_cents", 0))), "billed_cents")
        ref = bidx.get((geo, code)) or bidx.get(("ANY", code))
        if not ref:
            missing += 1
            findings.append({"index": idx, "code": code, "geo": geo, "billed_cents": billed, "status": "MISSING_BENCHMARK", "reason_codes": ["ITEMIZED_BILL_DEMAND", "BENCHMARK_REFERENCE_MISSING"]})
            continue
        bench = _cents(ref.get("benchmark_cents", ref.get("cash_cents", ref.get("median_cents", 0))), "benchmark_cents")
        threshold = int((Decimal(bench) * mult).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        overage = max(0, billed - threshold)
        status = "OVER_BENCHMARK" if overage > 0 else "WITHIN_BENCHMARK"
        if overage > 0:
            over += 1
            total_over += overage
        findings.append({"index": idx, "code": code, "geo": geo, "billed_cents": billed, "benchmark_cents": bench, "threshold_cents": threshold, "overage_cents": overage, "status": status, "reason_codes": ["OVER_BENCHMARK_10PCT"] if overage > 0 else ["WITHIN_BAND"]})
    gate = "ITEMIZED_BILL_DEMAND" if (missing > 0 and not bidx) or (missing == len(findings) and findings) else ("DISPUTE_OVER_BENCHMARK" if over > 0 else "READY")
    next_steps = []
    if gate == "ITEMIZED_BILL_DEMAND":
        next_steps.append("No valid benchmark/MRF rate available; request itemized bill and posted cash/self-pay/MRF rates in writing before paying.")
    elif over > 0:
        next_steps.append("Dispute over-benchmark lines with benchmark source and request cash-price correction/counter-offer.")
    else:
        next_steps.append("No over-benchmark lines detected from provided references; retain evidence.")
    return {"engine": "cash_price_benchmark_gate", "threshold_pct": str(threshold_pct), "gate_status": gate, "line_count": len(findings), "missing_benchmark_count": missing, "over_count": over, "total_overage_cents": total_over, "findings": findings, "next_steps": next_steps, "disclaimer": "Informational only. Verify benchmark provenance/source/date before dispute."}
