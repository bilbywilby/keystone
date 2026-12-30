"""Deterministic Patient Shadow EOB repricing engine (stdlib-only).

Reprices itemized lines against a caller-supplied benchmark cascade using strict
integer-cent and basis-point arithmetic. Rejects bool/float/invalid values fail-closed.
Informational only, not legal/financial advice.
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence

MODULE_VERSION = "1.0.0"
DEFAULT_THRESHOLD_BPS = 1000  # 10.00%
VALID_BASES = ("MPFS_OPPS", "MRF_CASH", "MRF_NEGOTIATED_MEDIAN", "STATE_MEDIAN")


def _require_int(value: Any, name: str, *, allow_zero: bool = True) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an int (bool/float rejected)")
    if allow_zero:
        if value < 0:
            raise ValueError(f"{name} must be >= 0")
    elif value <= 0:
        raise ValueError(f"{name} must be > 0")
    return value


def _require_nonempty_str(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty str")
    return value.strip()


def _mul_bps_round_half_up(amount_cents: int, bps: int) -> int:
    numerator = amount_cents * (10000 + bps)
    return (numerator + 5000) // 10000


def _variance_bps_round_half_up(billed_cents: int, benchmark_cents: int) -> int:
    diff = billed_cents - benchmark_cents
    if diff >= 0:
        return (diff * 10000 + (benchmark_cents // 2)) // benchmark_cents
    return -(((-diff) * 10000 + (benchmark_cents // 2)) // benchmark_cents)


def select_benchmark(benchmarks: Mapping[str, Any], priority: Sequence[str] = VALID_BASES) -> tuple[str | None, int | None]:
    if not isinstance(benchmarks, Mapping):
        raise ValueError("benchmarks must be a mapping")
    for key in benchmarks:
        if key not in VALID_BASES:
            raise ValueError(f"unsupported benchmark basis: {key}")
    if isinstance(priority, (str, bytes)) or not isinstance(priority, Sequence):
        raise ValueError("priority must be a sequence")
    for basis in priority:
        basis_s = _require_nonempty_str(basis, "priority_basis")
        if basis_s not in VALID_BASES:
            raise ValueError(f"unsupported priority basis: {basis_s}")
        raw = benchmarks.get(basis_s)
        if raw is not None:
            cents = _require_int(raw, f"benchmarks[{basis_s}]", allow_zero=False)
            return basis_s, cents
    return None, None


def reprice_line(line: Mapping[str, Any], *, threshold_bps: int = DEFAULT_THRESHOLD_BPS, priority: Sequence[str] = VALID_BASES) -> dict[str, Any]:
    if not isinstance(line, Mapping):
        raise ValueError("line must be a mapping")
    _require_int(threshold_bps, "threshold_bps", allow_zero=True)
    line_id = _require_nonempty_str(line.get("line_id"), "line_id")
    code = _require_nonempty_str(line.get("code"), "code")
    units = _require_int(line.get("units"), "units", allow_zero=False)
    billed_total_cents = _require_int(line.get("billed_total_cents"), "billed_total_cents", allow_zero=True)
    benchmarks = line.get("benchmarks", {})
    basis, unit_bench_cents = select_benchmark(benchmarks, priority=priority)
    if basis is None or unit_bench_cents is None:
        return {
            "line_id": line_id, "code": code, "units": units, "billed_total_cents": billed_total_cents,
            "variance_basis": None, "benchmark_total_cents": None, "allowed_ceiling_cents": None,
            "excess_over_benchmark_cents": None, "excess_over_ceiling_cents": None, "variance_bps": None,
            "status_code": "NO_BENCHMARK",
        }
    benchmark_total_cents = unit_bench_cents * units
    allowed_ceiling_cents = _mul_bps_round_half_up(benchmark_total_cents, threshold_bps)
    excess_over_benchmark_cents = max(0, billed_total_cents - benchmark_total_cents)
    excess_over_ceiling_cents = max(0, billed_total_cents - allowed_ceiling_cents)
    variance_bps = _variance_bps_round_half_up(billed_total_cents, benchmark_total_cents)
    status_code = "OVER_THRESHOLD_FLAG" if billed_total_cents > allowed_ceiling_cents else "WITHIN_THRESHOLD"
    return {
        "line_id": line_id, "code": code, "units": units, "billed_total_cents": billed_total_cents,
        "variance_basis": basis, "benchmark_total_cents": benchmark_total_cents,
        "allowed_ceiling_cents": allowed_ceiling_cents,
        "excess_over_benchmark_cents": excess_over_benchmark_cents,
        "excess_over_ceiling_cents": excess_over_ceiling_cents,
        "variance_bps": variance_bps, "status_code": status_code,
    }


def build_shadow_eob(lines: Sequence[Mapping[str, Any]], *, threshold_bps: int = DEFAULT_THRESHOLD_BPS, priority: Sequence[str] = VALID_BASES) -> dict[str, Any]:
    if isinstance(lines, (str, bytes)) or not isinstance(lines, Sequence):
        raise ValueError("lines must be a sequence of line mappings")
    if len(lines) == 0:
        raise ValueError("lines must not be empty")
    _require_int(threshold_bps, "threshold_bps", allow_zero=True)
    repriced = [reprice_line(line, threshold_bps=threshold_bps, priority=priority) for line in lines]
    total_billed_cents = sum(r["billed_total_cents"] for r in repriced)
    total_benchmark_cents = sum(r["benchmark_total_cents"] for r in repriced if r["benchmark_total_cents"] is not None)
    total_excess_over_benchmark_cents = sum(r["excess_over_benchmark_cents"] for r in repriced if r["excess_over_benchmark_cents"] is not None)
    total_excess_over_ceiling_cents = sum(r["excess_over_ceiling_cents"] for r in repriced if r["excess_over_ceiling_cents"] is not None)
    return {
        "module": "shadow_eob_reprice",
        "version": MODULE_VERSION,
        "threshold_bps": threshold_bps,
        "priority": list(priority),
        "summary": {
            "line_count": len(repriced),
            "flagged_count": sum(1 for r in repriced if r["status_code"] == "OVER_THRESHOLD_FLAG"),
            "no_benchmark_count": sum(1 for r in repriced if r["status_code"] == "NO_BENCHMARK"),
            "total_billed_cents": total_billed_cents,
            "total_benchmark_cents": total_benchmark_cents,
            "total_excess_over_benchmark_cents": total_excess_over_benchmark_cents,
            "total_excess_over_ceiling_cents": total_excess_over_ceiling_cents,
        },
        "lines": repriced,
        "disclaimer": "Informational only, not legal/financial advice. Verify benchmarks, codes, and source dates before disputing.",
    }
