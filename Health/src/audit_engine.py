# ==============================================================================
# Health/src/audit_engine.py
# Statutory Audit Rules Engine (SRC-02)
# ------------------------------------------------------------------------------
# Purpose:
#   Runs multi-statute Pennsylvania medical-debt forensic audit checks and emits
#   structured findings for downstream packet rendering.
#
# Rules covered (per module docstring): PA SOL accrual, FDCPA/FCEUA practices,
# NSA cost-sharing / network adequacy, 501(r) ECA moratorium, MPFS pricing
# heuristics for OON/emergency claims.
#
# Inputs/outputs:
#   - Input: normalized claim records (see schema.py) + rule/benchmark data
#   - Output: audit findings/violations with severity and evidence fields
#
# Run / verify:
#   python3 -m compileall -q Health/src/audit_engine.py
#   python3 -m unittest Health.tests.test_sol_math -v
# ==============================================================================
#!/usr/bin/env python3
"""Statutory Audit Rules Engine (SRC-02).

Multi-statute compliance checks for Pennsylvania medical debt forensic audits.

Rules covered:
  - PA 4-year statute of limitations accrual (SOL)
  - FDCPA Track A vs. FCEUA Track B debt collection practices
  - NSA cost-sharing caps (network adequacy)
  - 501(r) ECA moratorium on balance billing
  - MPFS pricing heuristics for out-of-network / emergency claims
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Dict, List, NamedTuple, Optional, Tuple

from src.schema import ClaimRecord, sanitize_claims_json, VAGUE_DENIAL_REASONS
from src.gpci_coverage import CoverageMap, UnverifiedGpciError

# ---------------------------------------------------------------------------
# Rule-benchmark container
# ---------------------------------------------------------------------------


class RuleBenchmark(NamedTuple):
    """Static rule parameters loaded from a JSON benchmark file.

    Versioning fields (added for the time-machine feature, Item 2):
      - version_id: stable label for this rule/rate revision
      - effective_start: first date this benchmark is in force (None = from the beginning)
      - effective_end: last date this benchmark is in force (None = permanent/no sunset)

    A claim is audited under the benchmark whose [effective_start, effective_end]
    window contains the claim's service_date.  This prevents evaluating historical
    claims against current-quarter rates (temporal/versioning blindness).
    """

    pa_sol_start_date: date          # DATE from which the 4-year SOL clock starts
    fdcpa_track_a_enabled: bool
    fceua_track_b_enabled: bool
    nsa_max_cost_share_pct: float       # Max patient cost-sharing % for in-network
    nsa_max_cost_share_out_pct: float   # Max patient cost-sharing % for out-of-network
    fifty_one_r_eca_start: date        # ECA moratorium start date (typically ACA enactment)
    fifty_one_r_eca_end: Optional[date] # End date or None = permanent
    mpfs_allowed_factor_in_network: float   # Multiplying factor for in-network allowed
    mpfs_allowed_factor_out_network: float  # Multiplying factor for out-of-network allowed
    version_id: str = "1.0"                  # rule/rate revision label
    effective_start: Optional[date] = None   # None = applicable from the beginning
    effective_end: Optional[date] = None     # None = permanent/no sunset


# ---------------------------------------------------------------------------
# Rule evaluation results
# ---------------------------------------------------------------------------


class AuditViolation(NamedTuple):
    """A single flagged violation found during audit evaluation."""

    rule_name: str
    severity: str  # "high", "medium", "low", "info"
    message: str
    claim_field: Optional[str] = None  # Which field triggered the rule


@dataclass
class Receipt:
    """Deterministic audit receipt shipped with every finding.

    All fields are reproducible from the inputs alone, so anyone who reruns
    the engine on the same claim + benchmark + checkout gets a byte-identical
    receipt:

      - input_hash: SHA-256 of the sanitized claim record (what was audited)
      - rule_version: the rule-set version stamped on the claim
      - rate_table_hash: SHA-256 of the benchmark/rate-table file used
      - commit: the source-control commit the engine ran from

    A receipt carries no timestamp and no PII, so it is safe to publish and
    safe to diff across reruns.
    """

    input_hash: str
    rule_version: str
    rate_table_hash: str
    commit: str
    receipt_schema_version: str = "1.0.0"


@dataclass
class AuditReport:
    """Structured audit report for a single claim."""

    claim_record: ClaimRecord
    violations: List[AuditViolation] = field(default_factory=list)
    summary: str = ""
    receipt: Optional[Receipt] = None

    def flagged_count(self) -> int:
        return len(self.violations)

    def high_severity_count(self) -> int:
        return sum(1 for v in self.violations if v.severity == "high")


# ---------------------------------------------------------------------------
# Receipt computation helpers
# ---------------------------------------------------------------------------


def _sha256_file(path: Path) -> str:
    """SHA-256 hex digest of a file's bytes (deterministic)."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _record_input_hash(record: ClaimRecord) -> str:
    """SHA-256 of the sanitized claim record as exported to JSON.

    Using to_json() (sort_keys=True) makes this deterministic across reruns
    and across processes.
    """
    return hashlib.sha256(record.to_json().encode("utf-8")).hexdigest()


def _get_git_commit(root: Path) -> str:
    """Best-effort source-control commit the engine ran from.

    Reads ``git rev-parse --short HEAD`` when a git repo is available, falls
    back to the short hash embedded in MANIFEST.sha256-adjacent metadata, and
    finally to ``unknown`` so the engine never hard-fails offline.
    """
    try:
        out = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            check=False,
        )
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip()
    except (OSError, FileNotFoundError):
        pass
    # Fallback: read the last line of MANIFEST.sha256 is not a commit; use a
    # stable placeholder so callers can still diff receipts structurally.
    return "unknown"


def build_receipt(
    record: ClaimRecord,
    benchmark_path: Path,
    root: Path,
    rule_version: Optional[str] = None,
) -> Receipt:
    """Build a deterministic audit receipt for a claim + benchmark + checkout.

    Args:
        record: the sanitized claim record being audited
        benchmark_path: the rate-table / benchmark file used
        root: repo root (for git commit discovery)
        rule_version: explicit rule version; falls back to record.rules_version
    """
    return Receipt(
        input_hash=_record_input_hash(record),
        rule_version=rule_version or record.rules_version or "1.0",
        rate_table_hash=(
            _sha256_file(benchmark_path)
            if isinstance(benchmark_path, Path) and benchmark_path.is_file()
            else "unknown"
        ),
        commit=_get_git_commit(root),
    )


# ---------------------------------------------------------------------------
# Engine – multi-statute evaluation
# ---------------------------------------------------------------------------


class AuditEngine:
    """Evaluates a ClaimRecord against the current rule benchmark."""

    def __init__(
        self,
        benchmark: RuleBenchmark,
        benchmark_path: Path | None = None,
        root: Path | None = None,
        coverage_map: CoverageMap | None = None,
    ) -> None:
        self.benchmark = benchmark
        self.benchmark_path = benchmark_path or DEFAULT_BENCHMARK_PATH
        self.root = root or Path(__file__).resolve().parents[2]
        self.coverage_map = coverage_map

    # ------------------------------------------------------------------
    # PA Statute of Limitations (4-year accrual)
    # ------------------------------------------------------------------
    def check_pa_sol(self, record: ClaimRecord) -> List[AuditViolation]:
        """PA 4-year SOL: accrual starts on date of service.

        If Date_of_Service + 4 years < today → time-barred (high).
        If within the window → info.
        """
        violations: List[AuditViolation] = []
        dos = record.service_date
        sol_deadline = date(dos.year + 4, dos.month, dos.day)

        today = date.today()
        if today > sol_deadline:
            violations.append(
                AuditViolation(
                    rule_name="PA_SOL_4YEAR",
                    severity="high",
                    message=f"Claim is time-barred: date of service {dos.isoformat()} + 4YR = {sol_deadline.isoformat()}, today is {today.isoformat()}",
                    claim_field="service_date",
                )
            )
        else:
            # Optional: compute remaining months
            remaining = (sol_deadline - today).days // 30
            if remaining > 0:
                violations.append(
                    AuditViolation(
                        rule_name="PA_SOL_4YEAR",
                        severity="info",
                        message=f"PA SOL window remains {remaining} months",
                    )
                )
        return violations

    # ------------------------------------------------------------------
    # FDCPA vs. FCEUA debt collection tracking
    # ------------------------------------------------------------------
    def check_fdcpa_fceua(
        self, record: ClaimRecord
    ) -> List[AuditViolation]:
        """FDCPA Track A / FCEUA Track B compliance.

        - FDCPA Track A applies to original creditors; Track B to third-party
          debt collectors.  We flag missing/placeholder denial reasons as
          potential FDCPA violations.
        - FCEUA Track B has specific requirements for notice content.
        """
        violations: List[AuditViolation] = []

        # Flag vague denial reasons (potential FDCPA/FCEUA misrepresentation)
        if record.denial_reason is not None:
            normalized = record.denial_reason.strip().lower()
            if normalized in VAGUE_DENIAL_REASONS:
                violations.append(
                    AuditViolation(
                        rule_name="FDCPA_FCEUA_VAGUE_DENIAL",
                        severity="medium",
                        message=f"Vague denial reason detected: '{record.denial_reason}' — may not satisfy FDCPA/FCEUA rationale requirements",
                        claim_field="denial_reason",
                    )
                )

        # Check for zero-payment without formal denial code (PA_ZERO_PAYMENT
        # style guard)
        if (
            record.allowed_amount > 0
            and record.paid_amount == 0
            and record.denial_reason is None
        ):
            violations.append(
                AuditViolation(
                    rule_name="PA_ZERO_PAYMENT",
                    severity="high",
                    message="Zero payment with no formal denial code — potential FDCPA/FCEUA violation",
                    claim_field="paid_amount",
                )
            )

        return violations

    # ------------------------------------------------------------------
    # NSA cost-sharing caps
    # ------------------------------------------------------------------
    def check_nsa_cost_sharing(self, record: ClaimRecord) -> List[AuditViolation]:
        """NSA cost-sharing caps — flag if patient share exceeds benchmark.

        Applies to both in-network and out-of-network claims depending on
        plan type (not modeled here; we check both thresholds).
        """
        violations: List[AuditViolation] = []

        # Patient cost-sharing % = paid / allowed (if allowed > 0)
        if record.allowed_amount > 0:
            # Note: this is a simplified %; real NSA checks use allowed/billed
            # or specific plan-specific cost-sharing percentages.
            # We'll flag if paid/allowed exceeds the out-of-network cap as a
            # proxy for further investigation.
            if record.billed_amount > 0:
                pct_in = (record.paid_amount / record.allowed_amount) * 100 if record.allowed_amount else 0
                pct_out = (record.paid_amount / record.billed_amount) * 100

                if pct_out > self.benchmark.nsa_max_cost_share_out_pct:
                    violations.append(
                        AuditViolation(
                            rule_name="NSA_COST_SHARE_OUT",
                            severity="medium",
                            message=f"Out-of-network cost-sharing {pct_out:.1f}% exceeds NSA cap "
                                    f"{self.benchmark.nsa_max_cost_share_out_pct:.1f}%",
                            claim_field="paid_amount",
                        )
                    )
                if pct_in > self.benchmark.nsa_max_cost_share_pct:
                    violations.append(
                        AuditViolation(
                            rule_name="NSA_COST_SHARE_IN",
                            severity="low",
                            message=f"In-network cost-sharing {pct_in:.1f}% exceeds NSA cap "
                                    f"{self.benchmark.nsa_max_cost_share_pct:.1f}%",
                            claim_field="paid_amount",
                        )
                    )
        return violations

    # ------------------------------------------------------------------
    # 501(r) ECA moratorium check
    # ------------------------------------------------------------------
    def check_fifty_one_r_eca(self, record: ClaimRecord) -> List[AuditViolation]:
        """501(r) ECA moratorium: balance billing prohibitions during ECA period.

        During the ECA (Enhanced Consumer Awareness), providers cannot balance-bill
        patients for emergency services at in-network rates.  If the service date
        falls within the moratorium window and billed > allowed, that's a flag.
        """
        violations: List[AuditViolation] = []

        dos = record.service_date
        eca_start = self.benchmark.fifty_one_r_eca_start
        eca_end = self.benchmark.fifty_one_r_eca_end

        # Check if service date falls within ECA window
        in_eca = False
        if dos >= eca_start:
            if eca_end is None or dos <= eca_end:
                in_eca = True

        if in_eca and record.allowed_amount > 0 and record.billed_amount > record.allowed_amount:
            # Balance billing during ECA — potential 501(r) violation
            violations.append(
                AuditViolation(
                    rule_name="FIFTY_ONE_R_ECA",
                    severity="high",
                    message=f"Balance billing during 501(r) ECA period: billed ${record.billed_amount/100:.2f} "
                            f"vs allowed ${record.allowed_amount/100:.2f} (service date {dos.isoformat()} within ECA)",
                    )
                )
        elif in_eca:
            violations.append(
                AuditViolation(
                    rule_name="FIFTY_ONE_R_ECA",
                    severity="info",
                    message=f"Claim within 501(r) ECA window but no balance billing detected",
                )
            )

        return violations

    # ------------------------------------------------------------------
    # MPFS pricing heuristics (coverage-aware: refuses to guess)
    # ------------------------------------------------------------------
    def check_mpfs_heuristics(self, record: ClaimRecord) -> List[AuditViolation]:
        """MPFS (Medicare Physician Fee Schedule) pricing heuristics.

        Coverage-aware (Item 3): when a :class:`CoverageMap` is attached to
        the engine, the claim's (rating_area, hcpcs_code) must have verified
        MPFS/GPCI data or the engine emits an ``MPFS_GPCI_UNVERIFIED``
        refusal finding instead of fabricating an estimate from fixed factors.

        Heuristics:
          - Assessable pair: expected allowed ≈ verified conversion_factor *
            total RVU * work GPCI; flag >5% deviation.
          - Refused pair: emit MPFS_GPCI_UNVERIFIED (info) — no guess.
          - No coverage map attached: fall back to the legacy fixed-factor
            heuristic (backward compatible).
        """
        violations: List[AuditViolation] = []

        if record.allowed_amount == 0 or record.billed_amount == 0:
            return violations

        # Legacy path: no coverage map attached → fixed-factor heuristic.
        if self.coverage_map is None:
            return self._mpfs_heuristics_legacy(record)

        # Coverage-aware path.
        ra = record.rating_area
        code = record.hcpcs_code
        if ra is None or code is None:
            violations.append(
                AuditViolation(
                    rule_name="MPFS_GPCI_UNVERIFIED",
                    severity="info",
                    message=(
                        "MPFS/GPCI assessment skipped: rating_area and "
                        "hcpcs_code are required but were not provided"
                    ),
                    claim_field="rating_area",
                )
            )
            return violations

        try:
            entry = self.coverage_map.require_code(ra, code)
        except UnverifiedGpciError as exc:
            violations.append(
                AuditViolation(
                    rule_name="MPFS_GPCI_UNVERIFIED",
                    severity="info",
                    message=(
                        f"Refused to guess MPFS/GPCI for {ra}/{code}: "
                        f"{exc.reason}. No verified pack data — not an "
                        f"overcharge determination."
                    ),
                    claim_field="hcpcs_code",
                )
            )
            return violations

        # Assessable: compute expected allowed from verified MPFS/GPCI data.
        mpfs = entry.mpfs
        gpci = entry.gpci
        if mpfs is None:
            violations.append(
                AuditViolation(
                    rule_name="MPFS_GPCI_UNVERIFIED",
                    severity="info",
                    message=(
                        f"Refused to guess MPFS/GPCI for {ra}/{code}: "
                        "no verified MPFS row"
                    ),
                    claim_field="hcpcs_code",
                )
            )
            return violations

        try:
            cf = Decimal(mpfs.get("conversion_factor", "0") or "0")
            work_rvu = Decimal(mpfs.get("work_rvu", "0") or "0")
            pe_rvu = Decimal(mpfs.get("pe_rvu_nonfac", "0") or "0")
            mp_rvu = Decimal(mpfs.get("mp_rvu", "0") or "0")
            work_gpci = Decimal(gpci.get("work_gpci", "0") or "0")
        except (InvalidOperation, ValueError, TypeError):
            violations.append(
                AuditViolation(
                    rule_name="MPFS_GPCI_UNVERIFIED",
                    severity="info",
                    message=(
                        f"Refused to guess MPFS/GPCI for {ra}/{code}: "
                        "unparseable verified data"
                    ),
                    claim_field="hcpcs_code",
                )
            )
            return violations

        total_rvu = work_rvu + pe_rvu + mp_rvu
        if total_rvu <= 0 or cf <= 0:
            return violations

        expected_allowed = int(cf * total_rvu * work_gpci)
        if record.billed_amount > 0:
            delta = abs(record.allowed_amount - expected_allowed)
            ratio = delta / record.billed_amount * 100
            if ratio > 5:
                violations.append(
                    AuditViolation(
                        rule_name="MPFS_GPCI_DEVIATION",
                        severity="low",
                        message=(
                            f"Allowed amount deviates {ratio:.1f}% from verified "
                            f"MPFS estimate for {ra}/{code} "
                            f"(billed={record.billed_amount}, expected≈{expected_allowed}, "
                            f"actual={record.allowed_amount})"
                        ),
                        claim_field="allowed_amount",
                    )
                )

        return violations

    def _mpfs_heuristics_legacy(self, record: ClaimRecord) -> List[AuditViolation]:
        """Original fixed-factor MPFS heuristic (backward compatible)."""
        violations: List[AuditViolation] = []

        if record.allowed_amount == 0 or record.billed_amount == 0:
            return violations

        expected_in = int(record.billed_amount * self.benchmark.mpfs_allowed_factor_in_network)
        expected_out = int(record.billed_amount * self.benchmark.mpfs_allowed_factor_out_network)

        if record.billed_amount > 0:
            delta_in = abs(record.allowed_amount - expected_in)
            ratio_in = delta_in / record.billed_amount * 100
            if ratio_in > 5:
                violations.append(
                    AuditViolation(
                        rule_name="MPFS_IN_NETWORK_DEVIATION",
                        severity="low",
                        message=f"In-network allowed amount deviates {ratio_in:.1f}% from MPFS heuristic "
                                f"(billed={record.billed_amount}, expected≈{expected_in}, actual={record.allowed_amount})",
                    )
                )

            delta_out = abs(record.allowed_amount - expected_out)
            ratio_out = delta_out / record.billed_amount * 100
            if ratio_out > 5:
                violations.append(
                    AuditViolation(
                        rule_name="MPFS_OUT_NETWORK_DEVIATION",
                        severity="low",
                        message=f"Out-of-network allowed amount deviates {ratio_out:.1f}% from MPFS heuristic "
                                f"(billed={record.billed_amount}, expected≈{expected_out}, actual={record.allowed_amount})",
                    )
                )

        return violations

    # ------------------------------------------------------------------
    # Policy ID format validation (PII fields are tokenized after sanitization,
    # so only non-PII identifiers like policy_id are checked here).
    # ------------------------------------------------------------------
    def _validate_id_format(self, record: ClaimRecord) -> List[AuditViolation]:
        """Flag policy IDs that don't match expected patterns.

        Heuristics:
          - policy_id should not be empty and should contain alphanumeric characters
        """
        violations: List[AuditViolation] = []

        # Policy ID: should not be empty and should have some format
        if not record.policy_id:
            violations.append(
                AuditViolation(
                    rule_name="ID_FORMAT_EMPTY",
                    severity="info",
                    message="Policy ID is empty — missing identifier for audit trail",
                    claim_field="policy_id",
                )
            )
        # Simple format check: at least some alphanumeric characters
        elif not any(c.isalnum() for c in record.policy_id):
            violations.append(
                AuditViolation(
                    rule_name="ID_FORMAT_POLICY",
                    severity="low",
                    message=f"Policy ID '{record.policy_id}' contains no alphanumeric characters",
                    claim_field="policy_id",
                )
            )

        return violations

    # ------------------------------------------------------------------
    # AMOUNT FLAGGING (review signals, no legal conclusion)
    # ------------------------------------------------------------------
    def check_amount_flags(self, record: ClaimRecord) -> List[AuditViolation]:
        if amount_flags_for_record is None:
            return []
        try:
            flags = amount_flags_for_record(record)
        except Exception:
            return [AuditViolation(rule_name="AMOUNT_FLAG_ERROR", severity="low", message="Amount flag evaluation failed (input error)", claim_field="billing")]
        out: List[AuditViolation] = []
        for f in flags:
            out.append(AuditViolation(
                rule_name=f"AMOUNT_FLAG_{f.code}",
                severity="medium",
                message=f"{f.message} (value={f.value}, threshold={f.threshold})",
                claim_field="billing",
            ))
        return out

    # ------------------------------------------------------------------
    # Full evaluation pipeline
    # ------------------------------------------------------------------
    def audit(self, record: ClaimRecord) -> AuditReport:
        """Run the full multi-statute evaluation pipeline and return an AuditReport."""
        all_violations: List[AuditViolation] = []

        all_violations.extend(self.check_pa_sol(record))
        all_violations.extend(self.check_fdcpa_fceua(record))
        all_violations.extend(self.check_nsa_cost_sharing(record))
        all_violations.extend(self.check_fifty_one_r_eca(record))
        all_violations.extend(self.check_mpfs_heuristics(record))
        all_violations.extend(self._validate_id_format(record))
        all_violations.extend(self.check_amount_flags(record))

        # De-duplicate by message text (simple approach)
        seen = set()
        unique_violations: List[AuditViolation] = []
        for v in all_violations:
            key = (v.rule_name, v.message)
            if key not in seen:
                seen.add(key)
                unique_violations.append(v)

        # Sort: high → medium → low → info
        severity_order = {"high": 0, "medium": 1, "low": 2, "info": 3}
        unique_violations.sort(key=lambda v: severity_order.get(v.severity, 9))

        summary_parts: List[str] = []
        for v in unique_violations:
            summary_parts.append(f"[{v.severity.upper()}] {v.rule_name}: {v.message}")

        summary = " | ".join(summary_parts) if summary_parts else "No violations found."

        receipt = build_receipt(record, self.benchmark_path, self.root)

        return AuditReport(
            claim_record=record,
            violations=unique_violations,
            summary=summary,
            receipt=receipt,
        )


# ---------------------------------------------------------------------------
# Benchmark loading / defaults
# ---------------------------------------------------------------------------


DEFAULT_BENCHMARK_PATH = Path(__file__).parent.parent / "benchmarks" / "default.json"

INITIAL_RULE_BENCHMARK: RuleBenchmark = RuleBenchmark(
    version_id="PA-2027-v1",
    effective_start=None,
    effective_end=None,
    pa_sol_start_date=date(2020, 1, 1),          # SOL starts at DOS for claims post-2020
    fdcpa_track_a_enabled=True,
    fceua_track_b_enabled=True,
    nsa_max_cost_share_pct=20.0,       # 20% max in-network patient cost-sharing
    nsa_max_cost_share_out_pct=40.0,   # 40% max out-of-network patient cost-sharing
    fifty_one_r_eca_start=date(2010, 3, 23),  # ACA Section 501(r) effective date
    fifty_one_r_eca_end=None,          # Permanent (no sunset in original law)
    mpfs_allowed_factor_in_network=0.85,     # Rough in-network % of billed
    mpfs_allowed_factor_out_network=0.65,    # Rough out-of-network % of billed
)


def load_benchmark(path: Path | str | None = None) -> RuleBenchmark:
    """Load a RuleBenchmark from a JSON file, falling back to defaults.

    Expected JSON keys (all optional, defaults applied for missing):
      version_id (str)
      effective_start (str, YYYY-MM-DD or null)
      effective_end (str, YYYY-MM-DD or null)
      pa_sol_start_date (str, YYYY-MM-DD)
      fdcpa_track_a_enabled (bool)
      fceua_track_b_enabled (bool)
      ns_a_max_cost_share_pct (float)
      ns_a_max_cost_share_out_pct (float)
      fifty_one_r_eca_start (str, YYYY-MM-DD)
      fifty_one_r_eca_end (str or null)
      mpfs_allowed_factor_in_network (float)
      mpfs_allowed_factor_out_network (float)
    """
    target = DEFAULT_BENCHMARK_PATH if path is None else Path(path)
    if not target.is_file():
        return INITIAL_RULE_BENCHMARK
    data = json.loads(target.read_text(encoding="utf-8"))
    # Parse dates
    def _parse_date_key(d: Any) -> Optional[date]:
        if d is None:
            return None
        if isinstance(d, date):
            return d
        if isinstance(d, str):
            try:
                return datetime.strptime(d, "%Y-%m-%d").date()
            except ValueError:
                return None
        return None

    def _parse_required_date_key(d: Any) -> date:
        parsed = _parse_date_key(d)
        if parsed is None:
            return INITIAL_RULE_BENCHMARK.pa_sol_start_date
        return parsed

    return RuleBenchmark(
        version_id=str(data.get("version_id", INITIAL_RULE_BENCHMARK.version_id)),
        effective_start=_parse_date_key(data.get("effective_start")),
        effective_end=_parse_date_key(data.get("effective_end")),
        pa_sol_start_date=_parse_required_date_key(data.get("pa_sol_start_date")),
        fdcpa_track_a_enabled=data.get("fdcpa_track_a_enabled", True),
        fceua_track_b_enabled=data.get("fceua_track_b_enabled", True),
        nsa_max_cost_share_pct=float(data.get("nsa_max_cost_share_pct", 20.0)),
        nsa_max_cost_share_out_pct=float(data.get("nsa_max_cost_share_out_pct", 40.0)),
        fifty_one_r_eca_start=_parse_required_date_key(data.get("fifty_one_r_eca_start")),
        fifty_one_r_eca_end=_parse_date_key(data.get("fifty_one_r_eca_end")),
        mpfs_allowed_factor_in_network=float(data.get("mpfs_allowed_factor_in_network", 0.85)),
        mpfs_allowed_factor_out_network=float(
            data.get("mpfs_allowed_factor_out_network", 0.65)
        ),
    )


# ---------------------------------------------------------------------------
# Versioned benchmark loading & selection (time-machine support, Item 2)
# ---------------------------------------------------------------------------


def load_benchmark_versions(dir_path: Path | str) -> List[RuleBenchmark]:
    """Load every *.json benchmark in a directory as a versioned RuleBenchmark.

    Each file is expected to carry a ``version_id`` plus optional
    ``effective_start``/``effective_end`` windows (see ``load_benchmark``).
    Returns benchmarks sorted by effective_start (None-first), so the caller
    can pick the revision in force on a given service_date.
    """
    directory = Path(dir_path)
    versions: List[RuleBenchmark] = []
    if not directory.is_dir():
        return versions
    for path in sorted(directory.glob("*.json")):
        try:
            versions.append(load_benchmark(path))
        except (json.JSONDecodeError, OSError, ValueError):
            # Skip malformed version files rather than failing the whole directory.
            continue
    # Stable sort: benchmarks with no effective_start first, then by date.
    versions.sort(key=lambda b: (b.effective_start is None, b.effective_start or date.min))
    return versions


def select_benchmark(
    versions: List[RuleBenchmark], service_date: date
) -> RuleBenchmark:
    """Pick the benchmark revision in force on ``service_date``.

    Selection rules:
      - A benchmark matches if effective_start <= service_date and
        (effective_end is None or service_date <= effective_end).
      - Among matches, the one with the latest effective_start wins (most
        specific revision).
      - If nothing matches, fall back to the benchmark with no effective
        window (effective_start is None and effective_end is None), then to
        the last-listed version.
    """
    if not versions:
        return INITIAL_RULE_BENCHMARK

    matches = [
        b
        for b in versions
        if (b.effective_start is None or b.effective_start <= service_date)
        and (b.effective_end is None or service_date <= b.effective_end)
    ]
    if matches:
        # Most specific = latest effective_start; None-treated-as-earliest.
        return max(matches, key=lambda b: b.effective_start or date.min)

    # No dated window covers the service date: prefer an evergreen benchmark.
    evergreen = [b for b in versions if b.effective_start is None and b.effective_end is None]
    if evergreen:
        return evergreen[0]
    return versions[-1]


def benchmark_in_force(
    versions_dir: Path | str, service_date: date
) -> RuleBenchmark:
    """Convenience: load all versions in a dir and select the one in force."""
    return select_benchmark(load_benchmark_versions(versions_dir), service_date)


def _violations_key(v: AuditViolation) -> Tuple[str, str]:
    return (v.rule_name, v.message)


def diff_reports(
    historical: AuditReport, current: AuditReport
) -> Dict[str, List[Dict[str, Any]]]:
    """Diff two AuditReports (historical vs current) into added/removed/changed.

    Returns:
      added: violations present in current but not historical
      removed: violations present in historical but not current
      severity_changed: same rule_name+message, different severity
    """
    hist = {_violations_key(v): v for v in historical.violations}
    curr = {_violations_key(v): v for v in current.violations}

    hist_keys = set(hist)
    curr_keys = set(curr)

    added = [curr[k] for k in sorted(curr_keys - hist_keys)]
    removed = [hist[k] for k in sorted(hist_keys - curr_keys)]
    common = hist_keys & curr_keys
    severity_changed = [
        {"rule_name": k[0], "message": k[1],
         "historical_severity": hist[k].severity,
         "current_severity": curr[k].severity}
        for k in sorted(common)
        if hist[k].severity != curr[k].severity
    ]

    return {
        "added": [
            {"rule_name": v.rule_name, "severity": v.severity, "message": v.message,
             "claim_field": v.claim_field} for v in added
        ],
        "removed": [
            {"rule_name": v.rule_name, "severity": v.severity, "message": v.message,
             "claim_field": v.claim_field} for v in removed
        ],
        "severity_changed": severity_changed,
    }


# ---------------------------------------------------------------------------
# CLI entry point (quick smoke test)
# ---------------------------------------------------------------------------

def _cli_main() -> None:
    """Quick CLI: audit a single claim JSON file and print the markdown report."""
    import sys
    from datetime import date

    if len(sys.argv) < 2:
        print("Usage: python -m src.audit_engine <claim_json_path>")
        sys.exit(1)

    claim_path = Path(sys.argv[1])
    if not claim_path.is_file():
        print(f"Error: file not found: {claim_path}")
        sys.exit(1)

    # Load claim record
    raw = json.loads(claim_path.read_text(encoding="utf-8"))
    record = ClaimRecord.from_raw_json(raw)

    # Load benchmark and audit
    benchmark = load_benchmark()
    engine = AuditEngine(benchmark)
    report = engine.audit(record)

    # Print markdown summary
    print(f"# Audit Report: {record.record_id[:8]}…")
    print()
    print(report.summary)
    print()
    if report.violations:
        print("## Flagged Violations")
        for v in report.violations:
            print(f"- **{v.rule_name}** ({v.severity}): {v.message}")
            if v.claim_field:
                print(f"  - Field: `{v.claim_field}`")
    else:
        print("No violations found — claim passes all rule checks.")
    print()
    print(f"*Audit run ID: {record.audit_run_id or 'n/a'}  |  Rules version: {record.rules_version}")


if __name__ == "__main__":
    _cli_main()