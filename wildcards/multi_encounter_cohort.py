"""Multi-encounter variance/cohorting detector (stdlib-only)."""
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


def analyze_multi_encounter_cohort(
    *,
    encounters: List[Dict[str, Any]],
    drift_pct: str = "10",
) -> Dict[str, Any]:
    drift = Decimal(str(drift_pct))
    if drift < 0:
        raise ValueError("drift_pct must be non-negative")
    groups: Dict[tuple, List[Dict[str, Any]]] = {}
    for idx, e in enumerate(encounters or []):
        if not isinstance(e, dict):
            raise ValueError(f"encounters[{idx}] must be an object")
        key = (str(e.get("facility_npi") or e.get("npi") or "").strip(), str(e.get("code") or e.get("cpt") or "").strip().upper())
        groups.setdefault(key, []).append(e)
    findings = []
    flagged = 0
    for (npi, code), rows in sorted(groups.items()):
        rows = sorted(rows, key=lambda r: str(r.get("date") or r.get("service_date") or ""))
        amounts = [_cents(r.get("billed_cents", r.get("amount_cents", 0)), "billed_cents") for r in rows]
        if len(amounts) < 2:
            continue
        first, last = amounts[0], amounts[-1]
        pct_change = None
        if first > 0:
            pct_change = ((Decimal(last - first) / Decimal(first)) * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        is_flagged = pct_change is not None and pct_change >= drift
        if is_flagged:
            flagged += 1
        findings.append({"facility_npi": npi, "code": code, "count": len(amounts), "first_cents": first, "last_cents": last, "delta_cents": last-first, "pct_change": str(pct_change) if pct_change is not None else None, "flagged": is_flagged, "reason_codes": ["SYSTEMIC_PRICE_CREEP"] if is_flagged else []})
    return {"engine": "multi_encounter_cohort", "drift_pct": str(drift), "group_count": len(findings), "flagged_count": flagged, "findings": findings, "next_steps": ["Use cohort drift evidence to request written pricing justification and consistent cash-rate terms."] if flagged else ["No multi-encounter drift detected from provided inputs."], "disclaimer": "Informational only. Verify encounter dates, coding, and facility identity."}
