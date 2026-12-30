"""PA charity-care (FAP) preflight + dispute escalation router (stdlib-only).

Informational only, not legal/financial advice. Uses versioned 2026 HHS Poverty
Guidelines (48 contiguous states + DC) as provided policy data; verify current
FPL/policy/agency requirements before use. Money is integer cents; no floats/bools.
"""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List

FPL_2026_BASE_CENTS = 1596000  # $15,960.00
FPL_2026_STEP_CENTS = 568000   # $5,680.00 per additional person (contiguous US/DC)
FPL_YEAR = 2026
FPL_SOURCE = "HHS Poverty Guidelines 2026 (48 contiguous states/DC; 91 FR 1797) - verify before use"


def _to_cents(v: Any, field: str) -> int:
    if isinstance(v, bool) or not isinstance(v, int):
        raise ValueError(f"{field} must be int cents")
    if v < 0:
        raise ValueError(f"{field} must be >= 0")
    return v


def _to_int(v: Any, field: str, *, min_v: int = 0) -> int:
    if isinstance(v, bool) or not isinstance(v, int):
        raise ValueError(f"{field} must be int")
    if v < min_v:
        raise ValueError(f"{field} must be >= {min_v}")
    return v


def _to_pct_decimal(v: Any, field: str) -> Decimal:
    # accept int/Decimal/str numeric percent like 200 or "200" or "200.0"; reject bool/float
    if isinstance(v, bool) or isinstance(v, float):
        raise ValueError(f"{field} must not be bool/float")
    try:
        d = Decimal(str(v))
    except Exception as e:
        raise ValueError(f"{field} invalid decimal") from e
    if not d.is_finite() or d < 0:
        raise ValueError(f"{field} must be finite and >= 0")
    return d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def fpl_2026_cents(household_size: int) -> int:
    n = _to_int(household_size, "household_size", min_v=1)
    return FPL_2026_BASE_CENTS + (n - 1) * FPL_2026_STEP_CENTS


def evaluate_fap_tier(*, household_size: int, annual_income_cents: int, billed_cents: int, anchor_rate_cents: int, free_care_max_fpl_pct: Any = 200, discount_max_fpl_pct: Any = 400, hardship_balance_to_income_pct: Any = 10, medicaid_screen_completed: bool = False) -> Dict[str, Any]:
    hs = _to_int(household_size, "household_size", min_v=1)
    income = _to_cents(annual_income_cents, "annual_income_cents")
    billed = _to_cents(billed_cents, "billed_cents")
    anchor = _to_cents(anchor_rate_cents, "anchor_rate_cents")
    free_max = _to_pct_decimal(free_care_max_fpl_pct, "free_care_max_fpl_pct")
    disc_max = _to_pct_decimal(discount_max_fpl_pct, "discount_max_fpl_pct")
    hardship_pct = _to_pct_decimal(hardship_balance_to_income_pct, "hardship_balance_to_income_pct")
    if not isinstance(medicaid_screen_completed, bool):
        raise ValueError("medicaid_screen_completed must be bool")

    fpl = fpl_2026_cents(hs)
    ratio_pct = (Decimal(income) * Decimal(100) / Decimal(fpl)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    medicaid_138 = ratio_pct <= Decimal("138.00")
    missing: List[str] = []
    if income == 0 and not medicaid_screen_completed:
        missing.append("MEDICAID_MA_SCREEN_REQUIRED")

    reasons: List[str] = []
    if medicaid_138:
        reasons.append("PA_MA_EXPANSION_138_FPL_CHECK")
    cap = min(billed, anchor) if anchor > 0 else billed
    if ratio_pct <= free_max:
        tier = "FREE_CARE"
        est = 0
        reasons.append("FAP_FREE_CARE_TIER")
    elif ratio_pct <= disc_max:
        tier = "DISCOUNTED_AGB"
        est = cap
        reasons.append("FAP_AGB_DISCOUNT_TIER")
    else:
        burden = (Decimal(billed) * Decimal(100) / Decimal(income)) if income > 0 else Decimal("100.00")
        if burden >= hardship_pct:
            tier = "HARDSHIP_SLIDING"
            est = cap
            reasons.append("FAP_CATASTROPHIC_HARDSHIP_TRIGGER")
        else:
            tier = "STANDARD_NEGOTIATION"
            est = cap
            reasons.append("DIRECT_PAY_110_ANCHOR_CAP")

    return {
        "ok": len(missing) == 0,
        "fpl_year": FPL_YEAR,
        "fpl_source": FPL_SOURCE,
        "household_size": hs,
        "fpl_benchmark_cents": fpl,
        "annual_income_cents": income,
        "income_fpl_pct": str(ratio_pct),
        "medicaid_expansion_138_eligible": medicaid_138,
        "tier": tier,
        "billed_cents": billed,
        "anchor_rate_cents": anchor,
        "estimated_max_payable_cents": est,
        "missing_prerequisites": missing,
        "reason_codes": reasons,
        "disclaimer": "Informational only; verify current FPL, Medicaid/FAP policy, and facility rules before relying on this result.",
    }


def route_pa_dispute(*, has_coverage_or_network_issue: bool = False, act_252_disclosure_violation: bool = False, gfe_variance_over_400_cents: bool = False, fap_noncompliance_or_improper_eca: bool = False, payer_eob_conflict: bool = False, hospital_responded: bool = True, days_since_initial_dispute: int = 0, response_sla_days: int = 30) -> Dict[str, Any]:
    for name, val in [("has_coverage_or_network_issue",has_coverage_or_network_issue),("act_252_disclosure_violation",act_252_disclosure_violation),("gfe_variance_over_400_cents",gfe_variance_over_400_cents),("fap_noncompliance_or_improper_eca",fap_noncompliance_or_improper_eca),("payer_eob_conflict",payer_eob_conflict),("hospital_responded",hospital_responded)]:
        if not isinstance(val, bool):
            raise ValueError(f"{name} must be bool")
    days = _to_int(days_since_initial_dispute, "days_since_initial_dispute", min_v=0)
    sla = _to_int(response_sla_days, "response_sla_days", min_v=0)

    routes: List[Dict[str, Any]] = []
    def add(agency: str, code: str):
        if not any(r["agency"] == agency for r in routes):
            routes.append({"agency": agency, "reason_codes": [code]})
        else:
            for r in routes:
                if r["agency"] == agency and code not in r["reason_codes"]:
                    r["reason_codes"].append(code)

    if gfe_variance_over_400_cents:
        add("CMS_NO_SURPRISES_HELPDESK", "CMS_SELF_PAY_GFE_400_PLUS")
    if has_coverage_or_network_issue or payer_eob_conflict or act_252_disclosure_violation:
        add("PA_INSURANCE_DEPARTMENT", "PID_COVERAGE_NETWORK_PARITY_OR_DISCLOSURE")
    if act_252_disclosure_violation or fap_noncompliance_or_improper_eca:
        add("PA_ATTORNEY_GENERAL_HEALTH_CARE", "PA_AG_DISCLOSURE_OR_FAP_ECA")
    if not routes and (not hospital_responded) and days >= sla:
        add("PA_ATTORNEY_GENERAL_HEALTH_CARE", "PA_AG_UNRESOLVED_SLA_FALLBACK")

    return {
        "ok": True,
        "primary_agency": routes[0]["agency"] if routes else "NONE",
        "routes": routes,
        "route_count": len(routes),
        "disclaimer": "Informational only; agency jurisdiction depends on facts and current law. Verify before filing.",
    }


def build_pa_fap_escalation(*, household_size: int, annual_income_cents: int, billed_cents: int, anchor_rate_cents: int, free_care_max_fpl_pct: Any = 200, discount_max_fpl_pct: Any = 400, hardship_balance_to_income_pct: Any = 10, medicaid_screen_completed: bool = False, has_coverage_or_network_issue: bool = False, act_252_disclosure_violation: bool = False, gfe_variance_over_400_cents: bool = False, fap_noncompliance_or_improper_eca: bool = False, payer_eob_conflict: bool = False, hospital_responded: bool = True, days_since_initial_dispute: int = 0, response_sla_days: int = 30) -> Dict[str, Any]:
    fap = evaluate_fap_tier(household_size=household_size, annual_income_cents=annual_income_cents, billed_cents=billed_cents, anchor_rate_cents=anchor_rate_cents, free_care_max_fpl_pct=free_care_max_fpl_pct, discount_max_fpl_pct=discount_max_fpl_pct, hardship_balance_to_income_pct=hardship_balance_to_income_pct, medicaid_screen_completed=medicaid_screen_completed)
    route = route_pa_dispute(has_coverage_or_network_issue=has_coverage_or_network_issue, act_252_disclosure_violation=act_252_disclosure_violation, gfe_variance_over_400_cents=gfe_variance_over_400_cents, fap_noncompliance_or_improper_eca=fap_noncompliance_or_improper_eca, payer_eob_conflict=payer_eob_conflict, hospital_responded=hospital_responded, days_since_initial_dispute=days_since_initial_dispute, response_sla_days=response_sla_days)
    return {
        "ok": bool(fap.get("ok")) and bool(route.get("ok")),
        "fap": fap,
        "escalation": route,
        "next_step": "screen_medicaid_then_apply_fap" if fap.get("medicaid_expansion_138_eligible") else ("apply_fap_if_eligible" if fap.get("tier") != "STANDARD_NEGOTIATION" else "negotiate_or_route"),
        "disclaimer": "Informational only, not legal or financial advice. Verify 2026 FPL, facility FAP policy, Medicaid/CHIP eligibility, and agency jurisdiction before action.",
    }
