"""Good Faith Estimate (GFE) drift & PPDR threshold engine (stdlib-only).

Compares pre-service GFE line estimates against itemized bill/actuals.
Flags the No Surprises Act self-pay PPDR $400 threshold and 120-day window.
Deterministic integer-cent math. No network.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Dict, List

PPDR_THRESHOLD_CENTS = 40000  # $400.00
PPDR_WINDOW_DAYS = 120


def _d(v: Any, field: str) -> date:
    if isinstance(v, date):
        return v
    if isinstance(v, str) and v.strip():
        return date.fromisoformat(v.strip())
    raise ValueError(f"{field} must be ISO date")


def _cents(v: Any, field: str) -> int:
    if isinstance(v, bool):
        raise ValueError(f"{field} must not be boolean")
    if isinstance(v, int):
        return v
    if isinstance(v, str) and v.strip():
        s = v.strip()
        if "." in s:
            parts = s.split(".")
            if len(parts) != 2 or not parts[0].lstrip("-").isdigit() or not parts[1].isdigit() or len(parts[1]) != 2:
                raise ValueError(f"{field} decimal string must be cents-precise (e.g. 12.34)")
            sign = -1 if s.startswith("-") else 1
            whole = parts[0].lstrip("-") or "0"
            return sign * (int(whole) * 100 + int(parts[1]))
        return int(s)
    raise ValueError(f"{field} must be integer cents or decimal string")


def evaluate_gfe_drift(
    *,
    gfe_lines: List[Dict[str, Any]],
    actual_lines: List[Dict[str, Any]],
    gfe_date: str | date | None = None,
    bill_date: str | date | None = None,
    as_of: str | date | None = None,
    threshold_cents: int = PPDR_THRESHOLD_CENTS,
    window_days: int = PPDR_WINDOW_DAYS,
) -> Dict[str, Any]:
    if isinstance(threshold_cents, bool) or not isinstance(threshold_cents, int):
        raise ValueError("threshold_cents must be an integer")
    if threshold_cents < 0:
        raise ValueError("threshold_cents must be non-negative")
    if isinstance(window_days, bool) or not isinstance(window_days, int):
        raise ValueError("window_days must be an integer")
    if window_days < 0:
        raise ValueError("window_days must be non-negative")

    def index(lines: List[Dict[str, Any]], kind: str) -> Dict[str, int]:
        out: Dict[str, int] = {}
        for idx, ln in enumerate(lines):
            if not isinstance(ln, dict):
                raise ValueError(f"{kind}_lines[{idx}] must be an object")
            key = str(ln.get("code") or ln.get("cpt") or ln.get("hcpcs") or ln.get("description") or "").strip().upper()
            if not key:
                key = f"__{kind}_{len(out)}__"
            amount = ln.get("cents") if "cents" in ln else ln.get("estimated_cents", ln.get("charged_cents", ln.get("billed_cents", ln.get("amount_cents", ln.get("billed_amount_usd")))))
            if amount is None:
                raise ValueError(f"{kind}_lines[{idx}] missing amount/cents")
            out[key] = out.get(key, 0) + _cents(amount, f"{kind}.cents")
        return out

    g = index(gfe_lines, "gfe")
    a = index(actual_lines, "actual")
    keys = sorted(set(g) | set(a))

    line_deltas = []
    gfe_total = 0
    actual_total = 0
    for k in keys:
        ge = g.get(k, 0)
        ac = a.get(k, 0)
        gfe_total += ge
        actual_total += ac
        line_deltas.append({
            "key": k,
            "gfe_cents": ge,
            "actual_cents": ac,
            "delta_cents": ac - ge,
        })
    line_deltas.sort(key=lambda r: (-abs(r["delta_cents"]), r["key"]))

    total_delta = actual_total - gfe_total
    over_threshold = total_delta >= threshold_cents
    reason_codes = []
    if over_threshold:
        reason_codes.append("PPDR_400_THRESHOLD_MET")
    if total_delta > 0 and not over_threshold:
        reason_codes.append("OVER_GFE_BELOW_PPDR_THRESHOLD")
    if any(r["gfe_cents"] == 0 and r["actual_cents"] > 0 for r in line_deltas):
        reason_codes.append("UNQUOTED_SERVICE_LINE")
    if any(r["actual_cents"] > r["gfe_cents"] for r in line_deltas):
        reason_codes.append("LINE_OVERAGE")

    deadline = None
    if bill_date is not None:
        bd = _d(bill_date, "bill_date")
        due = bd.toordinal() + window_days
        due_date = date.fromordinal(due)
        as_of_d = _d(as_of, "as_of") if as_of is not None else None
        days_remaining = (due_date - as_of_d).days if as_of_d else None
        deadline = {
            "bill_date": bd.isoformat(),
            "ppdr_due_date": due_date.isoformat(),
            "window_days": window_days,
            "as_of": as_of_d.isoformat() if as_of_d else None,
            "days_remaining": days_remaining,
            "expired": (days_remaining < 0) if days_remaining is not None else None,
        }
        if days_remaining is not None and days_remaining < 0 and over_threshold:
            reason_codes.append("PPDR_WINDOW_EXPIRED")

    next_steps = []
    if over_threshold and not (deadline and deadline.get("expired")):
        next_steps.append("GFE-vs-actual delta meets the $400 PPDR threshold; gather GFE, itemized bill, and file within the 120-day window if eligible.")
    if over_threshold and deadline and deadline.get("expired"):
        next_steps.append("PPDR threshold met but filing window appears expired; verify dates and consider other dispute/negotiation paths.")
    if not over_threshold and total_delta > 0:
        next_steps.append("Charges exceed GFE but are below the $400 PPDR threshold; request correction/discount in writing with line-item evidence.")
    if any(rc == "UNQUOTED_SERVICE_LINE" for rc in reason_codes):
        next_steps.append("Unquoted service lines detected; request a written explanation and convening-provider GFE coverage.")
    if not next_steps:
        next_steps.append("No GFE overage detected from provided inputs; retain GFE and itemized bill for records.")
    return {
        "gfe_date": _d(gfe_date, "gfe_date").isoformat() if gfe_date is not None else None,
        "gfe_total_cents": gfe_total,
        "actual_total_cents": actual_total,
        "delta_cents": total_delta,
        "threshold_cents": threshold_cents,
        "over_threshold": over_threshold,
        "ppdr_eligible": over_threshold,
        "deadline": deadline,
        "line_deltas": line_deltas,
        "reason_codes": sorted(set(reason_codes)),
        "next_steps": next_steps,
        "disclaimer": "Informational only. PPDR eligibility depends on qualifying self-pay/uninsured GFE context, billed-vs-GFE total, and timely filing. Verify facts before filing.",
    }
