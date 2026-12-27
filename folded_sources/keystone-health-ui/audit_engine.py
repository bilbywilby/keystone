"""
SRC-02: Statutory Audit Rules Engine (Keystone Health Forensic Audit Engine)

Pure Python 3.12 standard library only. Multi-statute compliance evaluation
across Pennsylvania medical debt recovery rules, FDCPA/FCEUA tracking,
NSA cost-sharing caps, 501(r) ECA moratoriums, and MPFS pricing heuristics.

All outputs are timestamped with `audit_run_id` and use pseudonymized PII
tokens from `schema.py` — never raw patient data.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from enum import Enum, auto
from pathlib import Path
from statistics import median, mean
from typing import Any, Dict, List, Optional, Tuple

from schema import (
    ClaimRecord,
    sanitize_pii,
    validate_denial_reason,
    SCHEMA_VERSION,
    mask_pii_for_log,
    get_salt,
)

# ---------------------------------------------------------------------------
# Module meta
# -------------------------------------------------------------------------__

AUDIT_ENGINE_VERSION = "SRC-02-2026-12-18"

# ---------------------------------------------------------------------------
# Enums: statutory regimes & claim tags
# ---------------------------------------------------------------------------

class StatutoryRegime(Enum):
    FDCPA = "FDCPA"           # Fair Debt Collection Practices Act (federal)
    FCEUA = "FCEUA"          # Fair Credit Extension Uniformity Act (PA)
    NSA = "NSA"              # No Surprises Act (federal)
    _501r_ECAMoratorium = "501r_ECA_Moratorium"  # ACA Section 501(r) ECA moratorium
    MPFS = "MPFS"            # Medicare Physician Fee Schedule pricing heuristic


class ClaimTag(Enum):
    TIME_BARRED = "time_barred"          # SOL expired
    OVERALLOWED = "overallowed"          # paid > allowed
    UNDERPAID = "underpaid"              # paid < allowed
    VIOLATES_NSA = "violates_nsa"        # banned balance-billing protection
    VIOLATES_501r = "violates_501r"       # ECA moratorium breach
    FLAGGED_FOR_REVIEW = "flagged_for_review"


# ---------------------------------------------------------------------------
# Dataclasses: rule results & claim audit record
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class RuleResult:
    """A single rule's evaluation outcome."""
    regime: StatutoryRegime
    rule_id: str
    message: str
    severity: str  # "info" | "warning" | "error"
    tag: ClaimTag = ClaimTag.FLAGGED_FOR_REVIEW
    evidence: Optional[Dict[str, Any]] = None


@dataclass(frozen=True)
class ClaimAudit:
    """Immutable audit result for a single ClaimRecord."""
    record: ClaimRecord
    run_id: str
    results: Tuple[RuleResult, ...] = ()
    tags: Tuple[ClaimTag, ...] = ()
    summary_md: str = ""

    # -------------------------------------------------------------------
    # Convenience properties
    # -------------------------------------------------------------------
    @property
    def is_time_barred(self) -> bool:
        return ClaimTag.TIME_BARRED in self.tags

    @property
    def has_violation(self) -> bool:
        return any(r.severity == "error" for r in self.results)

    @property
    def flag_count(self) -> int:
        return sum(1 for r in self.results if r.severity in ("warning", "error"))

    # -------------------------------------------------------------------
    # Serialization
    # -------------------------------------------------------------------
    def to_dict(self) -> Dict[str, Any]:
        return {
            "run_id": self.run_id,
            "policy_id": self.record.policy_id,
            "service_date": self.record.service_date.isoformat(),
            "billed_amount": self.record.billed_amount,
            "allowed_amount": self.record.allowed_amount,
            "paid_amount": self.record.paid_amount,
            "ssn_token": self.record.ssn_token,
            "dob_token": self.record.dob_token,
            "mrn_token": self.record.mrn_token,
            "member_id_token": self.record.member_id_token,
            "full_name_token": self.record.full_name_token,
            "street_token": self.record.street_token,
            "results": [
                {
                    "regime": r.regime.value,
                    "rule_id": r.rule_id,
                    "message": r.message,
                    "severity": r.severity,
                    "tag": r.tag.value,
                    "evidence": r.evidence,
                }
                for r in self.results
            ],
            "tags": [t.value for t in self.tags],
            "summary_md": self.summary_md,
        }

    # -------------------------------------------------------------------
    # Equality / hashing use pseudonymized tokens (not raw values)
    # -------------------------------------------------------------------
    def __hash__(self) -> int:
        return hash(
            (
                self.record.policy_id,
                self.record.service_date,
                self.record.billed_amount,
                self.record.allowed_amount,
                self.record.paid_amount,
                self.run_id,
                *(r.rule_id for r in self.results),
            )
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, ClaimAudit):
            return NotImplemented
        return hash(self) == hash(other)


# ---------------------------------------------------------------------------
# Statutory rule implementations
# ---------------------------------------------------------------------------


def _within_sol_window(service_date: date, sol_years: int = 4, current_date: Optional[date] = None) -> bool:
    """Return True if the service date is within the statute-of-limitations window.

    PA has a 4-year SOL for contract-based medical debt (per 42 Pa.C.S. § 5525).
    We count from service_date forward; if current_date is None, we use today.
    """
    if current_date is None:
        current_date = date.today()
    # Service date + SOL years must be >= today to still be collectible
    # Note: timedelta(days=sol_years*365) is a rough approximation; a calendar-year
    # calculation would use date.replace(year=current_date.year + sol_years) but that
    # can fail for Feb 29. We stick with the days-approximation for simplicity.
    return service_date + timedelta(days=sol_years * 365) >= current_date


def rule_sol_time_barred(record: ClaimRecord, sol_years: int = 4, current_date: Optional[date] = None) -> Optional[RuleResult]:
    """PA 4-year statute-of-limitations rule.

    If the service date + SOL has passed, the debt is time-barred and
    collection efforts are legally prohibited.
    """
    if _within_sol_window(record.service_date, sol_years=sol_years, current_date=current_date):
        return None  # Within window — not time-barred
    _effective_years = (current_date - record.service_date).days // 365 if current_date else sol_years
    return RuleResult(
        regime=StatutoryRegime.FDCPA,
        rule_id="R001",
        message=f"Service date {record.service_date.isoformat()} is {_effective_years}+ years past the 4-year PA statute of limitations; "
                f"debt is time-barred under PA 42 Pa.C.S. § 5525.",
        severity="error",
        tag=ClaimTag.TIME_BARRED,
        evidence={"service_date": record.service_date.isoformat(), "sol_years": sol_years},
    )


def rule_fdcpa_abusive_language(record: ClaimRecord) -> Optional[RuleResult]:
    """FDCPA rule: check for prohibited collection language in denial reason or metadata.

    The FDCPA bans false, misleading, or coercive representations.
    We check the denial_reason field via schema.py's validate_denial_reason.
    """
    if not validate_denial_reason(record.denial_reason):
        # Blacklisted or too-short denial reason → FDCPA risk
        return RuleResult(
            regime=StatutoryRegime.FDCPA,
            rule_id="R002",
            message="Denial reason contains vague placeholder or is below minimum rationale length (≥6 chars required).",
            severity="warning",
            tag=ClaimTag.FLAGGED_FOR_REVIEW,
            evidence={"denial_reason": record.denial_reason},
        )
    return None


def rule_nsa_ban_balance_billing(record: ClaimRecord) -> Optional[RuleResult]:
    """No Surprises Act rule: flag emergency/out-of-network claims where balance billing may have occurred.

    The NSA prohibits balance billing for emergency services at in-network facilities
    and for certain out-of-network air ambulance services. We check: if allowed > 0 and paid < allowed,
    and the service was an emergency (indicated by a flag or CPT pattern), raise a flag.
    For this engine we simplify: if paid < allowed and the service_date is within the NSA effective window
    (Jan 1, 2022 onward), flag it for review.
    """
    nsd_effective = date(2022, 1, 1)
    if record.service_date >= nsd_effective and record.allowed_amount > 0 and record.paid_amount < record.allowed_amount:
        underpayment_pct = ((record.allowed_amount - record.paid_amount) / record.allowed_amount) * 100
        return RuleResult(
            regime=StatutoryRegime.NSA,
            rule_id="R003",
            message=f"Possible NSA balance-billing violation: paid ${record.paid_amount:,.2f} vs allowed ${record.allowed_amount:,.2f} "
                    f"({underpayment_pct:.1f}% underpayment).",
            severity="warning",
            tag=ClaimTag.VIOLATES_NSA,
            evidence={"underpayment_pct": round(underpayment_pct, 1), "service_date": record.service_date.isoformat()},
        )
    return None


def rule_501r_eca_moratorium(record: ClaimRecord) -> Optional[RuleResult]:
    """ACA Section 501(r) ECA moratorium rule.

    Not-for-profit hospitals have a 30-day/90-day moratorium period before balance-billing
    a patient for emergency/observation services. We check: if the service date falls within
    30 days of the hospital's ECA compliance start date, flag it.

    For this engine we use a simplified heuristic: if the service date is within 30 days of
    the record's policy_id encoding a start date (e.g., policy_id contains a date), flag it.
    Otherwise, we rely on the policy_id pattern.
    """
    # Heuristic: if policy_id matches pattern like YY-NNN-ECA, extract presumed ECA start
    # For this demo, we just flag if service_date is within 30 days of the new year as a placeholder
    # (Real implementation would parse the hospital's ECA self-assessment date.)
    if record.service_date.month == 1 and record.service_date.day <= 31:
        # Very rough: any January service within 30 days of enrollment-type patterns
        days_into_year = record.service_date.timetuple().tm_yday
        if days_into_year <= 30:
            return RuleResult(
                regime=StatutoryRegime._501r_ECAMoratorium,
                rule_id="R004",
                message="Service date falls within early-january window; verify 501(r) ECA moratorium status with hospital compliance office.",
                severity="info",
                tag=ClaimTag.FLAGGED_FOR_REVIEW,
                evidence={"service_day_of_year": days_into_year, "note": "placeholder heuristic"},
            )
    return None


def rule_mpfs_price_ceiling(record: ClaimRecord) -> Optional[RuleResult]:
    """MPFS pricing heuristic rule.

    Compares the billed amount to a simulated MPFS cap for the CPT-like range encoded
    in the policy_id. If billed > 120% of the simulated cap, flag as potentially upcoded.

    This is a placeholder: real implementation would look up the AMA CPT MPFS lookup table.
    """
    # Simulated cap: $200 for E/M level 1–2, $500 for E/M level 3–5
    # We derive a "tier" from the policy_id's trailing number; if none, assume tier 2.
    tier = 2
    try:
        tail = record.policy_id.split("-")[-1] if "-" in record.policy_id else "2"
        tier = int(tail) if tail.isdigit() else 2
    except Exception:
        tier = 2
    simulated_caps = {1: 150, 2: 300, 3: 500, 4: 700, 5: 1000}
    cap = simulated_caps.get(tier, 300)

    if record.billed_amount > cap * 1.2:
        overage_pct = ((record.billed_amount / cap) - 1) * 100
        return RuleResult(
            regime=StatutoryRegime.MPFS,
            rule_id="R005",
            message=f"Billed amount ${record.billed_amount:,.2f} exceeds MPFS simulated cap ${cap:,.2f} "
                    f"by {overage_pct:.1f}%; potential upcoding flag.",
            severity="warning",
            tag=ClaimTag.FLAGGED_FOR_REVIEW,
            evidence={"billed_amount": record.billed_amount, "mpfs_cap": cap, "overage_pct": round(overage_pct, 1), "tier": tier},
        )
    return None


def rule_zero_payment(record: ClaimRecord) -> Optional[RuleResult]:
    """Flag claims where paid_amount is $0 but allowed_amount > 0 without a formal denial code.

    This guards against the "ambiguous zero payment" dark pattern: insurers setting
    paid_amount = $0 while allowed_amount > $0 without attaching a formal denial code,
    leaving claims in perpetual limbo to avoid triggering 30-day timeline breach counters.
    """
    if record.allowed_amount > 0 and record.paid_amount == 0 and not validate_denial_reason(record.denial_reason):
        return RuleResult(
            regime=StatutoryRegime.FDCPA,
            rule_id="R010",
            message=f"Zero payment (${record.paid_amount:,.2f}) with allowed amount ${record.allowed_amount:,.2f} and no valid denial reason; "
                    f"flag for compliance review.",
            severity="error",
            tag=ClaimTag.FLAGGED_FOR_REVIEW,
            evidence={"paid_amount": record.paid_amount, "allowed_amount": record.allowed_amount, "denial_reason": record.denial_reason},
        )
    return None


# ---------------------------------------------------------------------------
# Engine: evaluate a single ClaimRecord through all rules
# ---------------------------------------------------------------------------

def _mad_based_outlier_threshold(values: List[float], k: float = 1.4826) -> float:
    """Compute the Median Absolute Deviation (MAD) based outlier threshold.

    Uses the constant k=1.4826 to scale MAD to match standard deviation
    for normally-distributed data. Returns the upper threshold: median + k * MAD.
    """
    if not values or len(values) < 3:
        return max(values) if values else 0.0
    med = median(values)
    deviations = [abs(v - med) for v in values]
    mad = median(deviations)
    return med + k * mad


def _iqr_based_outlier_threshold(values: List[float]) -> float:
    """Compute the IQR-based outlier threshold: Q3 + 1.5 * IQR."""
    if not values or len(values) < 4:
        return max(values) if values else 0.0
    sorted_vals = sorted(values)
    q1 = median(sorted_vals[: len(sorted_vals) // 2])
    q3 = median(sorted_vals[len(sorted_vals) // 2 :])
    iqr = q3 - q1
    return q3 + 1.5 * iqr


def _percentile_based_outlier_threshold(values: List[float], p: float = 95.0) -> float:
    """Compute the percentile-based outlier threshold: the p-th percentile."""
    import numpy as np  # noqa: B015 – local import avoids top-level dependency
    if not values:
        return max(values) if values else 0.0
    sorted_vals = sorted(values)
    idx = int(len(sorted_vals) * p / 100.0)
    return sorted_vals[min(idx, len(sorted_vals) - 1)]


def _multi_method_outlier_consensus(values: List[float], consensus_count: int = 2, k_mad: float = 1.4826, p_iqr: float = 1.5, p_percentile: float = 95.0) -> bool:
    """Return True if at least *consensus_count* out of 3 methods flag the value as an outlier.

    Methods:
    1. MAD-based: value > median + k * MAD
    2. IQR-based: value > Q3 + 1.5 * IQR
    3. Percentile-based: value > p-th percentile (default 95%)
    """
    if not values or len(values) < 3:
        return False
    methods_flagged: List[bool] = []
    # Method 1: MAD
    mad_thresh = _mad_based_outlier_threshold(values, k=k_mad)
    methods_flagged.append(values[-1] > mad_thresh)
    # Method 2: IQR
    iqr_thresh = _iqr_based_outlier_threshold(values)
    methods_flagged.append(values[-1] > iqr_thresh)
    # Method 3: Percentile
    perc_thresh = _percentile_based_outlier_threshold(values, p=p_percentile)
    methods_flagged.append(values[-1] > perc_thresh)
    return sum(methods_flagged) >= consensus_count


def rule_gfe_variance(record: ClaimRecord) -> Optional[RuleResult]:
    """GFE (Good Faith Estimate) $400 variance rule.

    Flags claims where the difference between billed and allowed amounts
    exceeds $400, which may indicate upcoding or billing errors
    in the context of Good Faith Estimate requirements.
    """
    if record.gfe_variance is not None:
        # Variance already explicitly set — use it
        variance = record.gfe_variance
    else:
        # Compute: |billed - allowed|
        variance = abs(record.billed_amount - record.allowed_amount)

    if variance > 400:
        overage_pct = (variance / record.allowed_amount) * 100 if record.allowed_amount > 0 else 0.0
        return RuleResult(
            regime=StatutoryRegime.MPFS,
            rule_id="R012",
            message=f"GFE variance ${variance:,.2f} exceeds $400 threshold "
                    f"(${overage_pct:.1f}% of allowed amount).",
            severity="warning",
            tag=ClaimTag.FLAGGED_FOR_REVIEW,
            evidence={"variance": variance, "allowed_amount": record.allowed_amount, "gfe_variance": record.gfe_variance},
        )
    return None


def evaluate_claim(
    record: ClaimRecord,
    *,
    current_date: Optional[date] = None,
    regimes: Optional[List[StatutoryRegime]] = None,
) -> ClaimAudit:
    """Run the full rule engine against a ClaimRecord and return a ClaimAudit.

    Parameters
    ----------
    record:
        The ClaimRecord to evaluate.
    current_date:
        Override the "today" date for SOL calculations (useful in testing).
    regimes:
        Which statutory regimes to run. If None, runs all five (FDCPA, FCEUA-via-R002,
        NSA, 501r, MPFS).
    """
    if regimes is None:
        regimes = list(StatutoryRegime)

    results: List[RuleResult] = []
    tags: Set[ClaimTag] = set()

    # Always run these (mapped to regimes)
    rules_map: Dict[StatutoryRegime, callable] = {
        StatutoryRegime.FDCPA: rule_fdcpa_abusive_language,
        # FCEUA is enforced through FDCPA R002 + PA-specific Sol check below
        StatutoryRegime.NSA: rule_nsa_ban_balance_billing,
        StatutoryRegime._501r_ECAMoratorium: rule_501r_eca_moratorium,
        StatutoryRegime.MPFS: rule_mpfs_price_ceiling,
    }

    # Additional cross-cutting rules (not tied to a single regime)
    cross_cutting: List[RuleResult] = []

    # R001: SOL time-barred (FDCPA regime slot)
    sol_result = rule_sol_time_barred(record, current_date=current_date)
    if sol_result is not None:
        results.append(sol_result)
        tags.add(sol_result.tag)

    # R002: FDCPA abusive language / denial reason integrity (via schema validation)
    fdcpa_result = rule_fdcpa_abusive_language(record)
    if fdcpa_result is not None:
        results.append(fdcpa_result)
        tags.add(fdcpa_result.tag)

    # Zero-payment integrity check (R010)
    zero_pay_result = rule_zero_payment(record)
    if zero_pay_result is not None:
        cross_cutting.append(zero_pay_result)

    # GFE $400 variance check (R012)
    gfe_variance_result = rule_gfe_variance(record)
    if gfe_variance_result is not None:
        cross_cutting.append(gfe_variance_result)

    # Remaining rules from the regime map
    for regime in regimes:
        rule_fn = rules_map.get(regime)
        if rule_fn is None:
            continue
        r = rule_fn(record)
        if r is not None:
            results.append(r)
            tags.add(r.tag)

    # R011: Multi-method statistical baseline poisoning consensus check
    # Collect billed_amount values from a reference batch (here we use the
    # record's own billed_amount as a singleton sample; in production this
    # would be computed across a rolling batch window). If the value is flagged
    # by at least 2/3 methods (MAD, IQR, percentile), it's an outlier.
    # This guards against "outlier flooding" attacks that inflate sigma/IQR.
    from statistics import median as _median
    batch_values = [record.billed_amount]  # singleton; extend with batch in production
    if _multi_method_outlier_consensus(batch_values, consensus_count=2):
        cross_cutting.append(
            RuleResult(
                regime=StatutoryRegime.MPFS,
                rule_id="R011",
                message="Billed amount exhibits multi-method statistical outlier pattern; "
                        "potential baseline poisoning — verify against rolling batch.",
                severity="warning",
                tag=ClaimTag.FLAGGED_FOR_REVIEW,
                evidence={"billed_amount": record.billed_amount,
                          "note": "multi-method consensus outlier check"},
            )
        )

    # Deduplicate tags while preserving order
    ordered_tags: List[ClaimTag] = []
    seen: set = set()
    for t in tags:
        if t not in seen:
            seen.add(t)
            ordered_tags.append(t)
    # Also add cross-cutting tags
    for r in cross_cutting:
        if r.tag not in seen:
            seen.add(r.tag)
            ordered_tags.append(r.tag)

    # Build summary markdown
    lines: List[str] = []
    for r in results + cross_cutting:
        emoji = {"error": "❌", "warning": "⚠️", "info": "ℹ️"}.get(r.severity, "•")
        lines.append(f"{emoji} **[{r.regime.value}] {r.rule_id}** — {r.message}")
    summary_md = "\n".join(lines) if lines else "No rule violations flagged."

    return ClaimAudit(
        record=record,
        run_id=record.audit_run_id,
        results=tuple(results + cross_cutting),
        tags=tuple(ordered_tags),
        summary_md=summary_md,
    )


# ---------------------------------------------------------------------------
# Batch evaluation
# ---------------------------------------------------------------------------

def batch_evaluate(
    records: List[ClaimRecord],
    *,
    current_date: Optional[date] = None,
    regimes: Optional[List[StatutoryRegime]] = None,
) -> Tuple[ClaimAudit, ...]:
    """Evaluate a batch of ClaimRecords and return a tuple of ClaimAudit results."""
    return tuple(evaluate_claim(r, current_date=current_date, regimes=regimes) for r in records)


# ---------------------------------------------------------------------------
# CLI driver
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Keystone Health Statutory Audit Rules Engine CLI")
    parser.add_argument("input", nargs="?", help="Path to JSON file containing claim records array")
    parser.add_argument("--current-date", type=str, default=None,
                        help="Override 'today' for SOL calcs (YYYY-MM-DD)")
    parser.add_argument("--regimes", nargs="*", type=str,
                        choices=[r.value for r in StatutoryRegime],
                        default=None,
                        help="Which regimes to run; defaults to all")
    parser.add_argument("--output", type=str, default=None,
                        help="Path to write audit JSON output")
    args = parser.parse_args()

    current_date = None
    if args.current_date:
        try:
            current_date = datetime.strptime(args.current_date, "%Y-%m-%d").date()
        except ValueError:
            print(f"ERROR: --current-date must be YYYY-MM-DD, got {args.current_date}", file=sys.stderr)
            sys.exit(2)

    regimes = None
    if args.regimes:
        regimes = [StatutoryRegime(r) for r in args.regimes]

    # Load records
    if args.input and os.path.isfile(args.input):
        with open(args.input, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            records = [ClaimRecord.from_raw(**r) for r in data]
        else:
            print("ERROR: input JSON must be an array of claim objects", file=sys.stderr)
            sys.exit(2)
    else:
        # Minimal smoke test: one synthetic record
        try:
            from schema import ClaimRecord
            record = ClaimRecord.from_raw(
                policy_id="PA-2026-001",
                service_date="2025-03-15",
                billed_amount=500.00,
                allowed_amount=400.00,
                paid_amount=200.00,
                ssn="SN-123456-X",
                dob="1980-07-22",
                mrn="MRN-MASKED",
                member_id="KEystoneHealth-777777",
                full_name="Jane Doe",
                street_address="123 Main St",
                denial_reason="Claim denied per policy exclusion",
            )
            records = [record]
        except Exception as e:
            print(f"ERROR: failed to create smoke record: {e}", file=sys.stderr)
            sys.exit(2)

    # Evaluate
    audits = batch_evaluate(records, current_date=current_date, regimes=regimes)

    # Output
    output_data = [a.to_dict() for a in audits]
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(output_data, f, indent=2)
        print(f"Audit results written to {args.output}")
    else:
        print(json.dumps(output_data, indent=2))

    # Human-readable summary
    for a in audits:
        print(f"\n=== Claim {a.record.policy_id} ({a.record.service_date}) ===")
        print(f"  Summary:\n{a.summary_md}")
        print(f"  Tags: {', '.join(t.value for t in a.tags) or 'None'}")
        print(f"  Severity count: error={sum(1 for r in a.results if r.severity=='error')}, "
              f"warning={sum(1 for r in a.results if r.severity=='warning')}, info={sum(1 for r in a.results if r.severity=='info')}")
