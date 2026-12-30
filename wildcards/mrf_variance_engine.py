"""MRF-to-ledger variance engine (stdlib-only).

Compares billed/self-pay lines against MRF/cash/benchmark references keyed by
NPI + CPT/HCPCS. Uses Decimal for rate math and integer cents for money.
Deterministic reason codes; no network.
"""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional

BAND = Decimal("1.10")
CENTS = Decimal("0.01")
HUNDRED = Decimal("100")


def _to_decimal(v: Any, field: str) -> Decimal:
    if isinstance(v, Decimal):
        return v
    if isinstance(v, bool):
        raise ValueError(f"{field} must not be boolean")
    if isinstance(v, int):
        return Decimal(v)
    if isinstance(v, str) and v.strip():
        return Decimal(v.strip())
    raise ValueError(f"{field} must be decimal-compatible")


def _to_cents(v: Any, field: str) -> int:
    if isinstance(v, bool):
        raise ValueError(f"{field} must not be boolean")
    if isinstance(v, int):
        return v
    if isinstance(v, str) and v.strip():
        # accept "12.34" or "1234"
        s = v.strip()
        if "." in s:
            return int((_to_decimal(s, field) * HUNDRED).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        return int(s)
    raise ValueError(f"{field} must be integer cents or decimal string")


def _fmt_cents(c: int) -> str:
    sign = "-" if c < 0 else ""
    a = abs(c)
    return f"{sign}{a // 100}.{a % 100:02d}"


def evaluate_variance(
    *,
    billed_lines: List[Dict[str, Any]],
    reference_rows: List[Dict[str, Any]],
    default_band: str = "1.10",
) -> Dict[str, Any]:
    band = _to_decimal(default_band, "default_band")
    if band <= 0:
        raise ValueError("default_band must be > 0")

    # index reference by (npi, code)
    ref_index: Dict[tuple, Dict[str, Any]] = {}
    for row in reference_rows:
        npi = str(row.get("npi") or row.get("type2_npi") or "").strip()
        code = str(row.get("code") or row.get("cpt") or row.get("hcpcs") or "").strip().upper()
        if not npi or not code:
            continue
        ref_index[(npi, code)] = row

    findings: List[Dict[str, Any]] = []
    totals = {"lines": 0, "matched": 0, "over_band": 0, "missing_reference": 0}
    total_overage_cents = 0

    for i, line in enumerate(billed_lines):
        totals["lines"] += 1
        npi = str(line.get("npi") or line.get("facility_npi") or "").strip()
        code = str(line.get("code") or line.get("cpt") or line.get("hcpcs") or "").strip().upper()
        units = _to_decimal(line.get("units", 1), "units")
        if units <= 0:
            raise ValueError("units must be > 0")
        billed_cents = _to_cents(line.get("billed_cents") if "billed_cents" in line else line.get("charged_cents"), "billed_cents")
        billed_unit_cents = int((Decimal(billed_cents) / units).quantize(Decimal("1"), rounding=ROUND_HALF_UP))

        ref = ref_index.get((npi, code))
        base = {
            "line_index": i,
            "npi": npi,
            "code": code,
            "units": str(units.normalize()),
            "billed_cents": billed_cents,
            "billed_unit_cents": billed_unit_cents,
            "billed_unit_usd": _fmt_cents(billed_unit_cents),
        }
        if ref is None:
            totals["missing_reference"] += 1
            findings.append({**base, "status": "MISSING_REFERENCE", "reason_codes": ["MRF_REFERENCE_MISSING"], "overage_cents": None})
            continue

        totals["matched"] += 1
        # reference candidates (all cents)
        candidates: Dict[str, int] = {}
        for key in ("cash_cents", "gross_cents", "negotiated_cents", "median_cents", "p10_cents", "p90_cents", "gpci_benchmark_cents"):
            if key in ref and ref[key] is not None and ref[key] != "":
                candidates[key] = _to_cents(ref[key], key)

        reason_codes: List[str] = []
        threshold_cents: Optional[int] = None
        selected_basis = None
        # primary threshold: cash, then median, then gpci benchmark
        for basis in ("cash_cents", "median_cents", "gpci_benchmark_cents"):
            if basis in candidates:
                selected_basis = basis
                threshold_cents = int((Decimal(candidates[basis]) * band).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
                break

        overage_cents = None
        status = "WITHIN_BAND"
        if threshold_cents is not None:
            overage_cents = billed_unit_cents - threshold_cents
            if billed_unit_cents > threshold_cents:
                status = "OVER_BAND"
                totals["over_band"] += 1
                total_overage_cents += max(0, billed_unit_cents - threshold_cents) * int(units) if units == units.to_integral_value() else max(0, billed_unit_cents - threshold_cents)
                reason_codes.append("OVER_10PCT_BAND")
                if selected_basis == "cash_cents":
                    reason_codes.append("ABOVE_CASH_X_110")
                elif selected_basis == "median_cents":
                    reason_codes.append("ABOVE_MEDIAN_X_110")
                elif selected_basis == "gpci_benchmark_cents":
                    reason_codes.append("ABOVE_GPCI_X_110")
        else:
            status = "NO_THRESHOLD_REFERENCE"
            reason_codes.append("NO_BAND_BASIS")

        # percentile guardrails
        if "p90_cents" in candidates and billed_unit_cents > candidates["p90_cents"]:
            reason_codes.append("ABOVE_P90")
        if "p10_cents" in candidates and "cash_cents" in candidates and candidates["cash_cents"] < candidates["p10_cents"]:
            reason_codes.append("CASH_BELOW_P10_ANOMALY")

        findings.append({
            **base,
            "status": status,
            "selected_basis": selected_basis,
            "band": str(band.normalize()),
            "threshold_unit_cents": threshold_cents,
            "threshold_unit_usd": _fmt_cents(threshold_cents) if threshold_cents is not None else None,
            "overage_unit_cents": overage_cents,
            "reference": {k: candidates[k] for k in sorted(candidates)},
            "reason_codes": sorted(set(reason_codes)),
        })

    findings.sort(key=lambda r: (0 if r["status"] == "OVER_BAND" else 1 if r["status"] == "MISSING_REFERENCE" else 2, -(r.get("overage_unit_cents") or 0), r["npi"], r["code"], r["line_index"]))
    next_steps = []
    if totals["over_band"] > 0:
        next_steps.append("Dispute over-band lines in writing with MRF snapshot/cash-rate citation, NPI, code, and unit details.")
    if totals["missing_reference"] > 0:
        next_steps.append("Obtain MRF/reference rates for missing-reference lines before citing a price variance.")
    if not next_steps:
        next_steps.append("No over-band variance detected from provided references; keep MRF snapshot and bill for records.")
    return {
        "band": str(band.normalize()),
        "totals": {**totals, "total_overage_cents": total_overage_cents, "total_overage_usd": _fmt_cents(total_overage_cents)},
        "findings": findings,
        "next_steps": next_steps,
        "disclaimer": "Informational only. Verify MRF provenance, units, NPI/setting, and payer/patient contract before dispute. Posted MRF/cash rates are not by themselves a binding cap.",
    }
