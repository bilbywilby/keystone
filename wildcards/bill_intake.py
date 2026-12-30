"""Normalize real-world bill inputs (CSV/JSON lines) into canonical bill lines (stdlib-only)."""
from __future__ import annotations

import csv
import io
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List

from .money import to_cents as _money_to_cents

_CODE_KEYS = ("code", "cpt", "hcpcs", "procedure_code")
_BILLED_KEYS = ("billed_cents", "charged_cents", "amount_cents", "charge_cents", "billed", "charge", "amount")
_BENCH_KEYS = ("benchmark_cents", "cash_cents", "median_cents", "reference_cents", "allowed_cents", "posted_cash_cents")


def _pick(row: Dict[str, Any], keys: tuple[str, ...]) -> Any:
    for k in keys:
        if k in row and row[k] is not None and str(row[k]).strip() != "":
            return row[k]
    return None


def _to_cents_any(v: Any, field: str) -> int:
    # Accept int cents or dollar strings.
    if isinstance(v, bool) or isinstance(v, float):
        raise ValueError(f"{field} must not be bool/float")
    if isinstance(v, int):
        return v
    s = str(v).strip().replace("$", "").replace(",", "")
    if not s:
        raise ValueError(f"{field} empty")
    if "." in s:
        return int((Decimal(s) * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return _money_to_cents(s, field)


def normalize_bill_lines(lines: List[Dict[str, Any]]) -> Dict[str, Any]:
    out: List[Dict[str, Any]] = []
    errors: List[Dict[str, Any]] = []
    for idx, row in enumerate(lines or []):
        if not isinstance(row, dict):
            errors.append({"index": idx, "code": "INVALID_LINE", "message": "line must be object"})
            continue
        code = str(_pick(row, _CODE_KEYS) or "").strip().upper()
        billed_raw = _pick(row, _BILLED_KEYS)
        if not code or billed_raw is None:
            errors.append({"index": idx, "code": "MISSING_FIELD", "message": "code and billed amount required"})
            continue
        try:
            billed = _to_cents_any(billed_raw, "billed")
        except Exception as e:
            errors.append({"index": idx, "code": "INVALID_AMOUNT", "message": str(e)})
            continue
        item: Dict[str, Any] = {"code": code, "billed_cents": billed}
        for k in ("dos", "date_of_service", "provider", "npi", "description", "units", "modifiers"):
            if k in row and row[k] is not None and str(row[k]).strip() != "":
                item[k] = row[k]
        bench = _pick(row, _BENCH_KEYS)
        if bench is not None:
            try:
                item["benchmark_cents"] = _to_cents_any(bench, "benchmark")
            except Exception:
                pass
        out.append(item)
    return {"engine": "bill_intake", "line_count": len(out), "error_count": len(errors), "lines": out, "errors": errors,
            "summary": f"Normalized {len(out)} line(s); {len(errors)} error(s).",
            "next_steps": ["Review errors and fill missing code/amount fields before dispute generation."] if errors else ["Proceed to benchmark/dispute autopilot."],
            "disclaimer": "Informational only. Verify extracted line items against the original bill."}


def normalize_csv_bill(csv_text: str) -> Dict[str, Any]:
    reader = csv.DictReader(io.StringIO(csv_text))
    rows = []
    for row in reader:
        rows.append({(k or "").strip().lower(): (v or "").strip() for k, v in row.items()})
    return normalize_bill_lines(rows)
