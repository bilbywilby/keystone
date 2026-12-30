"""Cash-price vs benchmark gate (degrades to itemized-bill demand when no valid rate).

Stdlib-only, deterministic. Strict money normalization: integer cents or decimal
dollar strings; bool/float rejected. Explicit alias precedence to avoid
MRF/autopilot schema drift.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Dict, List, Mapping, Tuple

CASH_PRECEDENCE: Tuple[str, ...] = (
    "cash_cents", "cash_price_cents", "billed_cents", "charged_cents", "amount_cents",
    "cash_price", "cash_amount", "amount",
)
BENCH_PRECEDENCE: Tuple[str, ...] = (
    "benchmark_cents", "median_cents", "median_cash_cents", "cash_cents", "allowed_cents",
    "min_allowed_cents", "negotiated_cents",
    "benchmark_price", "median_price", "median_cash_price", "cash_price", "allowed_amount",
    "min_allowed", "negotiated_rate", "gross_charge",
)
CENT_KEYS = frozenset({
    "cash_cents", "cash_price_cents", "billed_cents", "charged_cents", "amount_cents",
    "benchmark_cents", "median_cents", "median_cash_cents", "allowed_cents", "min_allowed_cents", "negotiated_cents",
})


def _to_cents(key: str, value: Any) -> int:
    if isinstance(value, bool) or isinstance(value, float):
        raise ValueError(f"{key} must not be bool/float; use int cents or decimal string")
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        cleaned = value.strip().replace("$", "").replace(",", "")
        if not cleaned:
            raise ValueError(f"{key} must not be empty")
        try:
            parsed = Decimal(cleaned)
        except InvalidOperation as exc:
            raise ValueError(f"{key} invalid decimal string") from exc
        if key in CENT_KEYS:
            if parsed != parsed.to_integral_value():
                raise ValueError(f"{key} cent field must be an integer value")
            return int(parsed)
        return int((parsed * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    raise ValueError(f"{key} must be int cents or decimal string")


def _resolve_cents(row: Mapping[str, Any], precedence: Tuple[str, ...], *, default: int | None = None) -> Tuple[str | None, int | None]:
    # strict: validate any present alias value (even shadowed) to prevent poisoned inputs
    for key in precedence:
        if key in row and row[key] is not None and str(row[key]).strip() != "":
            _to_cents(key, row[key])
    for key in precedence:
        if key in row and row[key] is not None and str(row[key]).strip() != "":
            return key, _to_cents(key, row[key])
    return None, default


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
        cash_key, billed = _resolve_cents(line, CASH_PRECEDENCE, default=None)
        if billed is None:
            raise ValueError(f"billed_lines[{idx}] missing billed/cash amount")
        ref = bidx.get((geo, code)) or bidx.get(("ANY", code))
        if not ref:
            missing += 1
            findings.append({"index": idx, "code": code, "geo": geo, "billed_cents": billed, "billed_source": cash_key, "status": "MISSING_BENCHMARK", "reason_codes": ["ITEMIZED_BILL_DEMAND", "BENCHMARK_REFERENCE_MISSING"]})
            continue
        bench_key, bench = _resolve_cents(ref, BENCH_PRECEDENCE, default=None)
        if bench is None or bench <= 0:
            missing += 1
            findings.append({"index": idx, "code": code, "geo": geo, "billed_cents": billed, "billed_source": cash_key, "status": "MISSING_BENCHMARK", "reason_codes": ["ITEMIZED_BILL_DEMAND", "BENCHMARK_REFERENCE_MISSING"]})
            continue
        threshold = int((Decimal(bench) * mult).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        overage = max(0, billed - threshold)
        status = "OVER_BENCHMARK" if overage > 0 else "WITHIN_BENCHMARK"
        if overage > 0:
            over += 1
            total_over += overage
        ratio_pct = str(((Decimal(billed) * Decimal("100")) / Decimal(bench)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        findings.append({"index": idx, "code": code, "geo": geo, "billed_cents": billed, "billed_source": cash_key, "benchmark_cents": bench, "benchmark_source": bench_key, "threshold_cents": threshold, "overage_cents": overage, "ratio_pct": ratio_pct, "status": status, "reason_codes": ["OVER_BENCHMARK_10PCT"] if overage > 0 else ["WITHIN_BAND"]})
    gate = "ITEMIZED_BILL_DEMAND" if (missing > 0 and not bidx) or (missing == len(findings) and findings) else ("DISPUTE_OVER_BENCHMARK" if over > 0 else "READY")
    next_steps = []
    if gate == "ITEMIZED_BILL_DEMAND":
        next_steps.append("No valid benchmark/MRF rate available; request itemized bill and posted cash/self-pay/MRF rates in writing before paying.")
    elif over > 0:
        next_steps.append("Dispute over-benchmark lines with benchmark source and request cash-price correction/counter-offer.")
    else:
        next_steps.append("No over-benchmark lines detected from provided references; retain evidence.")
    summary = f"{over}/{len(findings)} line(s) over {pct}% benchmark; {missing} missing benchmark; total overage {total_over} cents. Gate: {gate}."
    return {"engine": "cash_price_benchmark_gate", "threshold_pct": str(pct), "gate_status": gate, "status": gate, "line_count": len(findings), "missing_benchmark_count": missing, "over_count": over, "total_overage_cents": total_over, "summary": summary, "findings": findings, "next_steps": next_steps, "disclaimer": "Informational only. Verify benchmark provenance/source/date before dispute."}
