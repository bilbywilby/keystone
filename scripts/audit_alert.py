#!/usr/bin/env python3
"""Monthly metric-change alert gate for PA health forensic audit metrics.

Purpose:
  Compare a previous-month metric snapshot against a current-month snapshot,
  compute the percent change per tracked metric, and raise an alert whenever
  the absolute percent change meets or exceeds that metric's configured
  threshold.  Stdlib only, no PHI, air-gapped safe.

Design notes / bug fixes (read before reusing):
  * Threshold keys are bare metric names -- "pennie_enrollment", not
    "pennie_enrollment_change_pct".  An earlier draft compared metric names
    against keys ending in "_change_pct", so no alert could ever fire.
  * pid_consumer_complaints threshold is 25.0 (not 10.0).
  * The example numbers in this module's docstring are FAKE sample data.  Do
    not treat them as a baseline or real enrollment; replace with live source
    values before production use.

Thresholds (absolute percent change that triggers an alert):
    METRIC_THRESHOLDS = {
        "pennie_enrollment": 10.0,      # 10% enrollment swing
        "cms_idr_initiations": 30.0,    # 30% IDR initiation swing
        "pid_consumer_complaints": 25.0,# 25% complaint swing
    }

Input (JSON) -- one file, metric name maps to either a number (current value)
or an object {"previous": <num|null>, "current": <num|null>, "change_pct": <num|null>}:
    {
      "audit_date": "2026-12-27",
      "pennie_enrollment": {"previous": 409972, "current": 400000},
      "pid_consumer_complaints": {"previous": 80, "current": 100}
    }

Output (JSON):
    {
      "audit_date": "...",
      "comparison_period": "Previous: 2026-11 | Current: 2026-12",
      "overall_status": "WARNING",   # or "OK"
      "alerts": [ {...} ],
      "metrics": { "<name>": {"previous":..,"current":..,"change_pct":..,"alert": bool} },
      "action_items": [ ... ]
    }

Usage:
    python3 scripts/audit_alert.py --file snapshot.json
    python3 scripts/audit_alert.py --previous nov.json --current dec.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

# ---------------------------------------------------------------------------
# Thresholds: bare metric names -> absolute percent change that triggers an alert.
# NOTE: keys intentionally do NOT end in "_change_pct" (see module docstring).
# ---------------------------------------------------------------------------
METRIC_THRESHOLDS: Dict[str, float] = {
    "pennie_enrollment": 10.0,
    "cms_idr_initiations": 30.0,
    "pid_consumer_complaints": 25.0,
}

TRACKED_METRICS = tuple(METRIC_THRESHOLDS.keys())


def _as_number(value: Any) -> Optional[float]:
    """Coerce a JSON value to float, or None if missing/non-numeric."""
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return None
    return None


def _extract(metric: Any) -> Tuple[Optional[float], Optional[float], Optional[float]]:
    """Return (previous, current, change_pct) from a metric value.

    Accepts a bare number (treated as current-only) or a dict with
    previous/current/change_pct fields.
    """
    if isinstance(metric, dict):
        previous = _as_number(metric.get("previous"))
        current = _as_number(metric.get("current"))
        change_pct = _as_number(metric.get("change_pct"))
        return previous, current, change_pct
    # Bare number: current only, no previous -> cannot compute change.
    current = _as_number(metric)
    return None, current, None


def _compute_change_pct(
    previous: Optional[float], current: Optional[float], change_pct: Optional[float]
) -> Optional[float]:
    """Best-effort percent change.  Returns None when not computable."""
    if change_pct is not None:
        return change_pct
    if previous is None or current is None:
        return None
    if previous == 0:
        return None  # avoid divide-by-zero; treat as insufficient data
    return round((current - previous) / previous * 100.0, 2)


def _status_for(change_pct: Optional[float], threshold: float) -> bool:
    """True when the change meets/exceeds the threshold (alert)."""
    if change_pct is None:
        return False
    return abs(change_pct) >= threshold


def _action_items(alerts: list[Dict[str, Any]]) -> list[str]:
    """Derive plain-language action items from raised alerts."""
    items: list[str] = []
    alerted = {a["metric"] for a in alerts}
    if "pennie_enrollment" in alerted:
        items.append(
            "Publish the enrollment deadline and any redo/redo-warning notices "
            "for affected months (e.g. Dec 10 redo warning, Jan 15 deadline)."
        )
    if "cms_idr_initiations" in alerted:
        items.append("Verify CMS IDR Gateway dispute-form intake and initiation counts.")
    if "pid_consumer_complaints" in alerted:
        items.append("Review PID consumer-complaint volume and notice backlog.")
    if not items:
        items.append("No metric thresholds breached this period.")
    return items


def evaluate(previous: Dict[str, Any], current: Dict[str, Any]) -> Dict[str, Any]:
    """Evaluate two snapshot dicts and return the alert payload.

    Each dict maps a metric name to either a number (current value) or an
    object {"previous":.., "current":.., "change_pct":..}.
    """
    metrics_out: Dict[str, Any] = {}
    alerts: list[Dict[str, Any]] = []

    for metric in TRACKED_METRICS:
        prev_v, curr_v, chg_v = _extract(previous.get(metric))
        # Prefer an explicit change_pct carried on the current side.
        _, curr_v2, chg_v2 = _extract(current.get(metric))
        current_val = curr_v2 if curr_v2 is not None else curr_v
        change_pct = chg_v2 if chg_v2 is not None else chg_v
        if change_pct is None:
            change_pct = _compute_change_pct(prev_v, current_val, None)

        threshold = METRIC_THRESHOLDS[metric]
        alert = _status_for(change_pct, threshold)
        metrics_out[metric] = {
            "previous": prev_v,
            "current": current_val,
            "change_pct": change_pct,
            "threshold_pct": threshold,
            "alert": alert,
        }
        if alert:
            alerts.append(
                {
                    "metric": metric,
                    "severity": "HIGH" if abs(change_pct) >= threshold * 2 else "MEDIUM",
                    "change_pct": change_pct,
                    "threshold_pct": threshold,
                    "previous": prev_v,
                    "current": current_val,
                }
            )

    overall_status = "WARNING" if alerts else "OK"
    return {
        "alerts": alerts,
        "metrics": metrics_out,
        "overall_status": overall_status,
        "action_items": _action_items(alerts),
    }


def load_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Monthly PA health metric-change alert gate.")
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--file", help="Single snapshot JSON containing metric objects.")
    group.add_argument("--previous", help="Previous-month snapshot JSON (flat metric->number).")
    ap.add_argument("--current", help="Current-month snapshot JSON (flat metric->number).")
    ap.add_argument("--audit-date", default="", help="Override audit_date in output.")
    ap.add_argument(
        "--comparison-period",
        default=None,
        help="Label for the comparison period in output (defaults to the file's value).",
    )
    return ap


def main(argv=None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)

    if args.file:
        data = load_json(Path(args.file))
        audit_date = args.audit_date or str(data.get("audit_date", ""))
        period = args.comparison_period or str(
            data.get("comparison_period", "Previous: <prior> | Current: <current>")
        )
        # Single-file mode: metrics live at top level as number or
        # {"previous":..,"current":..,"change_pct":..}.  Build previous/current
        # dicts carrying whatever fields are present so evaluate() can use them.
        previous: Dict[str, Any] = {}
        current: Dict[str, Any] = {}
        for metric in TRACKED_METRICS:
            raw = data.get(metric)
            prev_v, curr_v, chg_v = _extract(raw)
            previous[metric] = {"previous": prev_v} if prev_v is not None else {}
            current[metric] = {"current": curr_v}
            if chg_v is not None:
                current[metric]["change_pct"] = chg_v
        result = evaluate(previous, current)
    else:
        if not args.current:
            ap.error("--current is required when not using --file")
        previous = load_json(Path(args.previous)) if args.previous else {}
        current = load_json(Path(args.current))
        audit_date = args.audit_date or ""
        period = args.comparison_period or "Previous: <prior> | Current: <current>"
        result = evaluate(previous, current)

    output: Dict[str, Any] = {
        "audit_date": audit_date,
        "comparison_period": period,
        "overall_status": result["overall_status"],
        "alerts": result["alerts"],
        "metrics": result["metrics"],
        "action_items": result["action_items"],
    }
    print(json.dumps(output, indent=2, ensure_ascii=False))
    return 0 if result["overall_status"] == "OK" else 1


if __name__ == "__main__":
    raise SystemExit(main())
