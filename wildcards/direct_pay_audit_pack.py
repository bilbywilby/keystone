"""One-call direct-pay audit pack (benchmark + coding sanity + preflight + next steps)."""
from __future__ import annotations
from typing import Any, Dict, List
from .direct_pay_benchmark import benchmark_bill_lines
from .coding_overlay_check import check_coding_overlays
from .dispute_preflight_gate import run_dispute_preflight
from .case_next_steps import build_next_steps
from .cash_rate_snapshot_diff import diff_cash_rates
from .itemized_bill_completeness import check_itemized_bill_completeness
from .facility_fee_anomaly import detect_facility_fee_anomalies
from .reference_ceiling import compute_reference_ceiling
from .duplicate_line_detector import detect_duplicate_lines
from .pa_fap_escalation import build_pa_fap_escalation
from .shadow_eob_reprice import build_shadow_eob


def build_direct_pay_audit_pack(*, claim_id: str = "", lines: List[Dict[str, Any]], benchmark_source: str = "", benchmark_date: str = "", threshold_pct: int = 10, text: str = "", cohort_size: int = 0, min_k: int = 11, lang: str = "en", posted_rates: List[Dict[str, Any]] | None = None, snapshot_source: str = "", snapshot_date: str = "", provider_name: str = "", provider_npi: str = "", posted_cash_rates: List[Dict[str, Any]] | None = None, state_median_rates: List[Dict[str, Any]] | None = None, medicare_rates: List[Dict[str, Any]] | None = None, household_size: int | None = None, annual_income_cents: int | None = None, anchor_rate_cents: int | None = None, free_care_max_fpl_pct: Any = 200, discount_max_fpl_pct: Any = 400, hardship_balance_to_income_pct: Any = 10, medicaid_screen_completed: bool = False, has_coverage_or_network_issue: bool = False, act_252_disclosure_violation: bool = False, gfe_variance_over_400_cents: bool = False, fap_noncompliance_or_improper_eca: bool = False, payer_eob_conflict: bool = False, hospital_responded: bool = True, days_since_initial_dispute: int = 0, response_sla_days: int = 30, shadow_lines: List[Dict[str, Any]] | None = None, shadow_threshold_bps: int = 1000) -> Dict[str, Any]:
    completeness = check_itemized_bill_completeness(lines=lines, claim_id=claim_id, provider_name=provider_name, provider_npi=provider_npi)
    bench = benchmark_bill_lines(lines, threshold_pct=threshold_pct, benchmark_source=benchmark_source, benchmark_date=benchmark_date)
    coding = check_coding_overlays(lines)
    facility = detect_facility_fee_anomalies(lines)
    duplicates = detect_duplicate_lines(lines=lines)
    preflight = run_dispute_preflight(lines=lines, benchmark_source=benchmark_source, benchmark_date=benchmark_date, threshold_pct=threshold_pct, text=text, cohort_size=cohort_size, min_k=min_k)
    snapshot = diff_cash_rates(lines=lines, posted_rates=list(posted_rates or []), threshold_pct=threshold_pct, snapshot_source=snapshot_source, snapshot_date=snapshot_date) if posted_rates is not None else None
    ref_ceiling = compute_reference_ceiling(lines=lines, posted_cash_rates=posted_cash_rates, state_median_rates=state_median_rates, medicare_rates=medicare_rates, threshold_pct=threshold_pct, snapshot_source=snapshot_source or benchmark_source, snapshot_date=snapshot_date or benchmark_date) if any(x is not None for x in [posted_cash_rates, state_median_rates, medicare_rates]) else None
    next_steps = build_next_steps(lang=lang, blocked=(not preflight.get("ready_to_compile")) or (not completeness.get("ok")), unverified_term_ids=[], missing_evidence=(not bench.get("source_verified")) or (not completeness.get("ok")), expired_window=False, disclosure_blocked=not (preflight.get("disclosure") or {}).get("ok"))
    out = {
        "claim_id": claim_id,
        "ok": bool(preflight.get("ready_to_compile")) and bool(coding.get("ok")) and bool(completeness.get("ok")),
        "completeness": completeness,
        "benchmark": bench,
        "coding_overlay": coding,
        "facility_fee_anomalies": facility,
        "duplicate_lines": duplicates,
        "preflight": preflight,
        "next_steps": next_steps,
        "disclaimer": "Informational only, not legal or financial advice. Verify benchmarks, codes, dates, notices, and eligibility before disputing.",
    }
    if snapshot is not None:
        out["cash_rate_snapshot_diff"] = snapshot
    if ref_ceiling is not None:
        out["reference_ceiling"] = ref_ceiling
    if shadow_lines is not None:
        out["shadow_eob_reprice"] = build_shadow_eob(lines=list(shadow_lines), threshold_bps=shadow_threshold_bps)
    if household_size is not None and annual_income_cents is not None:
        billed_total = int(bench.get("total_billed_cents") or 0)
        anchor = anchor_rate_cents if anchor_rate_cents is not None else int(bench.get("total_target_cents") or 0)
        out["pa_fap_escalation"] = build_pa_fap_escalation(
            household_size=household_size,
            annual_income_cents=annual_income_cents,
            billed_cents=billed_total,
            anchor_rate_cents=anchor,
            free_care_max_fpl_pct=free_care_max_fpl_pct,
            discount_max_fpl_pct=discount_max_fpl_pct,
            hardship_balance_to_income_pct=hardship_balance_to_income_pct,
            medicaid_screen_completed=medicaid_screen_completed,
            has_coverage_or_network_issue=has_coverage_or_network_issue,
            act_252_disclosure_violation=act_252_disclosure_violation,
            gfe_variance_over_400_cents=gfe_variance_over_400_cents,
            fap_noncompliance_or_improper_eca=fap_noncompliance_or_improper_eca,
            payer_eob_conflict=payer_eob_conflict,
            hospital_responded=hospital_responded,
            days_since_initial_dispute=days_since_initial_dispute,
            response_sla_days=response_sla_days,
        )
    return out
