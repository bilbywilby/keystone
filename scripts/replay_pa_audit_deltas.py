#!/usr/bin/env python3
"""Zero-dependency differential replay harness for FMV/GPCI/NCCI-like audit deltas.

Purpose:
  Replay fixture JSONL inputs against expected delta JSONL and fail closed on any
  cent/multiplier/indicator/risk mismatch.

Notes:
  - stdlib-only; deterministic Decimal (ROUND_HALF_UP) for quantized comparisons
  - optional evaluator callback; default evaluator is self-contained fallback
  - exit codes aligned to repo convention: 0 pass, 1 mismatch, 2 input/error
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any, Callable

TWO_DP = Decimal("0.01")
FOUR_DP = Decimal("0.0001")
VALID_RA = {"RA1", "RA2", "RA3", "RA4", "RA5", "RA6", "RA7", "RA8", "RA9"}
VALID_FLAGS = {"PASS", "POTENTIAL_AUDIT", "CRITICAL_OVERCHARGE"}


@dataclass(frozen=True)
class DeltaMismatch:
    claim_id: str
    field: str
    expected: Any
    actual: Any
    detail: str


def _reject_non_finite_json(token: str) -> Any:
    raise ValueError(f"Non-finite JSON token rejected: {token}")


def _strict_int(value: Any, field: str, claim_id: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{claim_id}: {field} must be integer, got {value!r}")
    return value


def _strict_decimal(value: Any, field: str, claim_id: str, quant: Decimal) -> Decimal:
    if isinstance(value, (bool, int, float)):
        raise ValueError(f"{claim_id}: {field} must be decimal string, got {type(value).__name__}")
    if not isinstance(value, str):
        raise ValueError(f"{claim_id}: {field} must be string")
    try:
        dec = Decimal(value.strip())
    except InvalidOperation as exc:
        raise ValueError(f"{claim_id}: invalid decimal in {field}: {value!r}") from exc
    if not dec.is_finite():
        raise ValueError(f"{claim_id}: non-finite decimal in {field}")
    return dec.quantize(quant, rounding=ROUND_HALF_UP)


def _open_nofollow(path: Path) -> str:
    flags = os.O_RDONLY
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(str(path), flags)
    with os.fdopen(fd, "r", encoding="utf-8") as handle:
        return handle.read()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    raw = _open_nofollow(path)
    rows: list[dict[str, Any]] = []
    for idx, line in enumerate(raw.splitlines(), start=1):
        stripped = line.strip()
        if not stripped:
            continue
        obj = json.loads(stripped, parse_constant=_reject_non_finite_json)
        if not isinstance(obj, dict):
            raise ValueError(f"{path}:{idx}: JSONL entry must be an object")
        rows.append(obj)
    return rows


def compute_fmv_cents(base_rvu_total: Decimal, gpci_multiplier: Decimal, conversion_factor_cents: int,
                      is_facility: bool, facility_factor: Decimal = Decimal("0.9200")) -> int:
    adj_rvu = base_rvu_total * gpci_multiplier
    if is_facility:
        adj_rvu = adj_rvu * facility_factor
    raw_cents = Decimal(conversion_factor_cents) * adj_rvu
    return int(raw_cents.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def default_pa_audit_evaluator(fixture: dict[str, Any]) -> dict[str, Any]:
    ra = str(fixture.get("rating_area", "")).strip()
    if ra not in VALID_RA:
        raise ValueError(f"Unsupported rating_area: {ra!r}")
    claim_id = str(fixture.get("claim_id", "<unknown>"))
    cf_cents = _strict_int(fixture["conversion_factor_cents"], "conversion_factor_cents", claim_id)
    rvu = _strict_decimal(fixture["rvu_total"], "rvu_total", claim_id, FOUR_DP)
    is_facility = bool(fixture.get("is_facility", False))
    gpci_override = fixture.get("gpci_multiplier_override")
    ncci_pairs = fixture.get("ncci_pairs", [])
    if gpci_override is not None:
        gpci_mult = _strict_decimal(gpci_override, "gpci_multiplier_override", claim_id, FOUR_DP)
    else:
        default_map = {"RA1":"1.0000","RA2":"0.9850","RA3":"0.9900","RA4":"0.9750","RA5":"0.9800","RA6":"0.9700","RA7":"1.0350","RA8":"0.9950","RA9":"1.0100"}
        gpci_mult = Decimal(default_map[ra]).quantize(FOUR_DP, rounding=ROUND_HALF_UP)
    fmv_cents = compute_fmv_cents(rvu, gpci_mult, cf_cents, is_facility)
    billed_cents = _strict_int(fixture["billed_cents"], "billed_cents", claim_id)
    ncci_blocked = False
    ncci_indicator = "NONE"
    if isinstance(ncci_pairs, list):
        for pair in ncci_pairs:
            if isinstance(pair, dict) and pair.get("active", True) and pair.get("indicator") == "0":
                ncci_blocked = True
                ncci_indicator = "0"
                break
            if isinstance(pair, dict) and pair.get("active", True) and pair.get("indicator") == "1":
                ncci_indicator = "1"
    ratio = Decimal(billed_cents) / Decimal(max(fmv_cents, 1))
    if ncci_blocked or ratio >= Decimal("2.50"):
        risk_flag = "CRITICAL_OVERCHARGE"
    elif ratio >= Decimal("1.50"):
        risk_flag = "POTENTIAL_AUDIT"
    else:
        risk_flag = "PASS"
    return {"claim_id": claim_id, "gpci_multiplier": f"{gpci_mult:.4f}", "fmv_cents": fmv_cents,
            "ncci_blocked": ncci_blocked, "ncci_indicator": ncci_indicator, "risk_flag": risk_flag}


def compare_fixture_deltas(fixtures: list[dict[str, Any]], expected_deltas: list[dict[str, Any]],
                           evaluator: Callable[[dict[str, Any]], dict[str, Any]] = default_pa_audit_evaluator) -> list[DeltaMismatch]:
    expected_by_id: dict[str, dict[str, Any]] = {}
    mismatches: list[DeltaMismatch] = []
    for row in expected_deltas:
        cid = str(row.get("claim_id", "")).strip()
        if not cid:
            mismatches.append(DeltaMismatch("<missing>", "claim_id", "non-empty", None, "Missing claim_id")); continue
        if cid in expected_by_id:
            mismatches.append(DeltaMismatch(cid, "claim_id", "unique", "duplicate", "Duplicate expected row")); continue
        expected_by_id[cid] = row
    seen_ids: set[str] = set()
    for fixture in fixtures:
        cid = str(fixture.get("claim_id", "")).strip()
        if not cid or cid in seen_ids:
            mismatches.append(DeltaMismatch(cid or "<missing>", "claim_id", "unique", cid, "Invalid/dup fixture")); continue
        seen_ids.add(cid)
        exp = expected_by_id.get(cid)
        if exp is None:
            mismatches.append(DeltaMismatch(cid, "<expected>", "present", "missing", "No expected delta row")); continue
        actual = evaluator(fixture)
        exp_gpci = _strict_decimal(exp["expected_gpci_multiplier"], "expected_gpci_multiplier", cid, FOUR_DP)
        act_gpci = _strict_decimal(actual["gpci_multiplier"], "gpci_multiplier", cid, FOUR_DP)
        if exp_gpci != act_gpci:
            mismatches.append(DeltaMismatch(cid, "gpci_multiplier", str(exp_gpci), str(act_gpci), "GPCI mismatch"))
        exp_fmv = _strict_int(exp["expected_fmv_cents"], "expected_fmv_cents", cid)
        act_fmv = _strict_int(actual["fmv_cents"], "fmv_cents", cid)
        if exp_fmv != act_fmv:
            mismatches.append(DeltaMismatch(cid, "fmv_cents", exp_fmv, act_fmv, f"delta={act_fmv-exp_fmv} cents"))
        exp_blocked = bool(exp["expected_ncci_blocked"]); act_blocked = bool(actual["ncci_blocked"])
        if exp_blocked != act_blocked:
            mismatches.append(DeltaMismatch(cid, "ncci_blocked", exp_blocked, act_blocked, "NCCI block mismatch"))
        exp_ind = str(exp.get("expected_ncci_indicator", "NONE")); act_ind = str(actual.get("ncci_indicator", "NONE"))
        if exp_ind != act_ind:
            mismatches.append(DeltaMismatch(cid, "ncci_indicator", exp_ind, act_ind, "NCCI indicator mismatch"))
        exp_flag = str(exp["expected_risk_flag"])
        if exp_flag not in VALID_FLAGS:
            mismatches.append(DeltaMismatch(cid, "expected_risk_flag", "valid flag", exp_flag, "Invalid flag"))
        elif actual["risk_flag"] != exp_flag:
            mismatches.append(DeltaMismatch(cid, "risk_flag", exp_flag, actual["risk_flag"], "Risk flag mismatch"))
    for cid in sorted(set(expected_by_id.keys()) - seen_ids):
        mismatches.append(DeltaMismatch(cid, "<fixture>", "present", "missing", "Missing fixture input"))
    return mismatches


def digest_jsonl(path: Path) -> str:
    return hashlib.sha256(_open_nofollow(path).encode("utf-8")).hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Replay audit fixtures against expected JSONL deltas.")
    parser.add_argument("fixtures_jsonl", type=Path)
    parser.add_argument("expected_jsonl", type=Path)
    args = parser.parse_args(argv)
    try:
        fixtures = load_jsonl(args.fixtures_jsonl)
        expected = load_jsonl(args.expected_jsonl)
        mismatches = compare_fixture_deltas(fixtures, expected)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    if mismatches:
        for m in mismatches:
            print(f"MISMATCH claim={m.claim_id} field={m.field} expected={m.expected!r} actual={m.actual!r} ({m.detail})", file=sys.stderr)
        return 1
    print(f"OK: {len(fixtures)} fixture(s) matched fixtures_sha256={digest_jsonl(args.fixtures_jsonl)[:12]} expected_sha256={digest_jsonl(args.expected_jsonl)[:12]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
