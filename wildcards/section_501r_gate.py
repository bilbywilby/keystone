"""Deterministic IRC Section 501(r) hospital billing & FAP gate (stdlib only)."""

from __future__ import annotations

from datetime import date
from typing import Any


def _parse_iso_date(raw: str | None) -> date | None:
    if not raw:
        return None
    return date.fromisoformat(str(raw).strip()[:10])


def evaluate_501r_gate(payload: dict[str, Any]) -> dict[str, Any]:
    """Evaluate hospital FAP compliance, 240-day notification window, and ECA holds.

    Expected payload keys:
      - hospital_tax_exempt_501c3: bool
      - bill_date: ISO YYYY-MM-DD (optional)
      - first_post_discharge_statement_date: ISO YYYY-MM-DD (optional)
      - as_of_date: ISO YYYY-MM-DD (optional)
      - fap_application_pending: bool
      - eca_actions_taken: list[str]  (e.g. ["collections", "credit_report", "lawsuit"])
      - billed_above_agb: bool
      - agb_method: str (optional: "lookback" | "prospective")
    """
    if not isinstance(payload, dict):
        raise ValueError("payload must be an object")
    is_501c3 = bool(payload.get("hospital_tax_exempt_501c3", False))
    raw_actions = payload.get("eca_actions_taken") or []
    if not isinstance(raw_actions, list):
        raise ValueError("eca_actions_taken must be a list")
    eca_actions = sorted({str(a).strip().lower() for a in raw_actions if str(a).strip()})
    fap_pending = bool(payload.get("fap_application_pending", False))
    billed_above_agb = bool(payload.get("billed_above_agb", False))

    bill_dt = _parse_iso_date(payload.get("bill_date"))
    stmt_dt = _parse_iso_date(payload.get("first_post_discharge_statement_date"))
    as_of_dt = _parse_iso_date(payload.get("as_of_date")) or date.today()

    notification_window_end = None
    in_240_day_window = False
    if stmt_dt is not None:
        notification_window_end = date.fromordinal(stmt_dt.toordinal() + 240)
        in_240_day_window = as_of_dt <= notification_window_end

    flags: list[dict[str, str]] = []
    if not is_501c3:
        flags.append({"code": "NON_501C3_HOSPITAL", "severity": "info"})
    else:
        if in_240_day_window and eca_actions:
            flags.append({"code": "ECA_DURING_240_DAY_WINDOW", "severity": "high"})
        if fap_pending and eca_actions:
            flags.append({"code": "ECA_WHILE_FAP_PENDING", "severity": "high"})
        if billed_above_agb:
            flags.append({"code": "EXCEEDS_AGB_LIMIT", "severity": "high"})
        if bill_dt is not None and stmt_dt is None:
            flags.append({"code": "MISSING_STATEMENT_DATE_FOR_240D", "severity": "medium"})

    gate_status = "HOLD_ECA_AND_DEMAND_FAP" if any(f["severity"] == "high" for f in flags) else "REVIEW_REQUIRED"
    if is_501c3 and not flags:
        gate_status = "NO_501R_FLAG_DETECTED"

    next_steps = []
    if gate_status == "HOLD_ECA_AND_DEMAND_FAP":
        next_steps.append("Pause extraordinary collection actions and request the hospital's FAP/AGB review in writing.")
    if any(f["code"] == "ECA_WHILE_FAP_PENDING" for f in flags):
        next_steps.append("FAP application appears pending; request ECA hold and keep proof of submission date.")
    if any(f["code"] == "EXCEEDS_AGB_LIMIT" for f in flags):
        next_steps.append("Charges may exceed AGB for an FAP-eligible patient; request corrected AGB-limited balance.")
    if not next_steps:
        next_steps.append("No 501(r) hold triggered from provided inputs; verify 501(c)(3) status, FAP policy, and dates.")
    return {
        "engine": "section_501r_gate",
        "hospital_tax_exempt_501c3": is_501c3,
        "gate_status": gate_status,
        "as_of_date": as_of_dt.isoformat(),
        "notification_window_end": notification_window_end.isoformat() if notification_window_end else None,
        "in_240_day_window": in_240_day_window,
        "eca_actions_taken": eca_actions,
        "agb_method": str(payload.get("agb_method") or "unspecified"),
        "flags": flags,
        "next_steps": next_steps,
    }
