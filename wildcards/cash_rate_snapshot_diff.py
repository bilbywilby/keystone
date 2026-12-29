"""Compare billed lines to a posted-cash snapshot (stdlib-only, informational)."""
from __future__ import annotations
import hashlib, json
from typing import Any, Dict, List


def _cents(v: Any, name: str) -> int:
    if isinstance(v, bool) or not isinstance(v, int) or v < 0:
        raise TypeError(f"{name} must be non-negative int cents")
    return v


def diff_cash_rates(*, lines: List[Dict[str, Any]], posted_rates: List[Dict[str, Any]], threshold_pct: int = 10, snapshot_source: str = "", snapshot_date: str = "") -> Dict[str, Any]:
    by_code = {}
    for r in posted_rates or []:
        if isinstance(r, dict) and r.get("code"):
            by_code[str(r["code"])] = r
    snapshot_hash = hashlib.sha256(json.dumps(posted_rates or [], sort_keys=True, separators=(",",":")).encode("utf-8")).hexdigest()
    out = []
    flagged = 0
    missing = 0
    for i, line in enumerate(lines or []):
        code = str((line or {}).get("code") or "")
        billed = _cents((line or {}).get("billed_cents", 0), "billed_cents")
        ref = by_code.get(code)
        if not ref:
            missing += 1
            out.append({"line_id": str((line or {}).get("line_id") or f"line_{i+1}"), "code": code, "billed_cents": billed, "posted_cash_cents": None, "over_threshold": False, "issue": "NO_POSTED_RATE"})
            continue
        posted = _cents(ref.get("posted_cash_cents", 0), "posted_cash_cents")
        over = posted > 0 and (billed * 100 > posted * (100 + threshold_pct))
        if over: flagged += 1
        out.append({"line_id": str((line or {}).get("line_id") or f"line_{i+1}"), "code": code, "billed_cents": billed, "posted_cash_cents": posted, "delta_cents": billed-posted, "over_threshold": over, "threshold_pct": threshold_pct})
    source_verified = bool(snapshot_source.strip()) and bool(snapshot_date.strip())
    issues = [] if source_verified else [{"code":"UNVERIFIED_BENCHMARK_SOURCE"}]
    if missing: issues.append({"code":"MISSING_POSTED_RATE","count":missing})
    return {"ok": source_verified and missing == 0, "source_verified": source_verified, "snapshot_source": snapshot_source, "snapshot_date": snapshot_date, "snapshot_sha256": snapshot_hash, "threshold_pct": threshold_pct, "line_count": len(out), "flagged_count": flagged, "missing_rate_count": missing, "lines": out, "issues": issues, "disclaimer":"Informational only; verify posted cash snapshot source/date."}
