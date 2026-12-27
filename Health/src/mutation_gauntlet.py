# ==============================================================================
# Health/src/mutation_gauntlet.py
# Mutation Gauntlet for golden-claim verdict stability (Item 4)
# ------------------------------------------------------------------------------
# Purpose:
#   Apply deterministic mutations to golden claim fixtures (dates, modifiers,
#   units, COB order, amounts), rerun the audit engine on each mutated claim,
#   and compare the resulting verdict against the baseline.  CI fails
#   (non-zero exit) when a verdict changes *without a recorded reason* -- so
#   intentional rule/rate changes are allowed only when a maintainer has
#   explicitly logged a reason in the reasons registry.
#
# Design (fail-closed, no guessing):
#   - Every mutation is deterministic (same seed → same mutated claim).
#   - The "verdict" is the canonical set of audit violations plus a claim
#     fingerprint covering every field a mutation can touch (service_date,
#     billed/allowed/paid amounts, denial_reason, rating_area, hcpcs_code,
#     line_items with modifiers/units/codes/amounts, cob_loop_2430).  This
#     makes the gauntlet meaningful for *all* mutation types, including ones
#     the ClaimRecord dataclass does not directly consume.
#   - A reasons registry (mutation_gauntlet_reasons.json) maps mutation_id →
#     human reason.  Verdict changes with no registered reason fail CI.
#
# Zero-dependency stdlib-only.  No PII; fingerprints are SHA-256 of billing
# metadata only.
#
# Run / verify:
#   python3 -m compileall -q Health/src/mutation_gauntlet.py
#   python3 -m unittest Health.tests.test_mutation_gauntlet -v
# ==============================================================================
#!/usr/bin/env python3
"""Mutation gauntlet: verdict stability under deterministic claim mutations."""

from __future__ import annotations

import copy
import hashlib
import json
import os
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from src.audit_engine import AuditEngine, INITIAL_RULE_BENCHMARK
from src.gpci_coverage import CoverageMap
from src.schema import ClaimRecord


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Mutation:
    """A single deterministic mutation to apply to a claim fixture."""

    mutation_id: str          # e.g. "EXP-2023-001-ML:date_shift:+30"
    mutation_type: str        # date_shift | modifier_change | unit_change | cob_reorder | amount_scale
    target: str               # field or line-item target descriptor
    value: Any                # mutation parameter (days, new modifier, etc.)
    applies_to: str           # fixture record_id this mutation targets


@dataclass
class Verdict:
    """Canonical audit verdict for a (possibly mutated) claim."""

    record_id: str
    violations: List[Tuple[str, str, str]]  # (rule_name, severity, message)
    claim_fingerprint: str                  # SHA-256 over mutated claim fields

    def as_tuple(self) -> Tuple[str, ...]:
        return (
            self.record_id,
            self.claim_fingerprint,
            tuple(sorted(self.violations)),
        )


@dataclass
class MutationResult:
    """Outcome of running one mutation against the baseline."""

    mutation: Mutation
    baseline_verdict: Verdict
    mutated_verdict: Verdict
    changed: bool
    reason: Optional[str]  # recorded reason from the reasons registry, if any

    @property
    def unexplained_change(self) -> bool:
        return self.changed and not self.reason

    @property
    def baseline_violation_count(self) -> int:
        return len(self.baseline_verdict.violations)

    @property
    def mutated_violation_count(self) -> int:
        return len(self.mutated_verdict.violations)


# ---------------------------------------------------------------------------
# Claim fingerprint (covers every field a mutation can touch)
# ---------------------------------------------------------------------------


def _canonical_claim_fields(claim: Dict[str, Any]) -> Dict[str, Any]:
    """Extract the fields mutations can touch, in canonical sorted form.

    Excludes PII.  Includes billing/clinical metadata only.
    """
    fields: Dict[str, Any] = {
        "service_date": claim.get("service_date"),
        "dos_start": claim.get("claim_summary", {}).get("dos_start"),
        "dos_end": claim.get("claim_summary", {}).get("dos_end"),
        "billed_amount": claim.get("billed_amount"),
        "allowed_amount": claim.get("allowed_amount"),
        "paid_amount": claim.get("paid_amount"),
        "denial_reason": claim.get("denial_reason"),
        "rating_area": claim.get("metadata", {}).get("rating_area")
        or claim.get("rating_area"),
        "hcpcs_code": claim.get("metadata", {}).get("hcpcs_code")
        or claim.get("hcpcs_code"),
    }
    # claim_summary monetary amounts (multiline/COB fixtures store amounts here)
    cs = claim.get("claim_summary")
    if isinstance(cs, dict):
        fields["cs_billed_cents"] = cs.get("billed_cents")
        fields["cs_allowed_cents"] = cs.get("allowed_cents")
        fields["cs_paid_cents"] = cs.get("paid_cents")
        fields["cs_patient_resp_cents"] = cs.get("patient_resp_cents")
    # line_items (modifiers, units, codes, amounts) – order-normalized.
    # Look at top-level, claim_summary, and findings[].line_items.
    line_items = (
        claim.get("line_items")
        or (claim.get("claim_summary") or {}).get("line_items")
        or []
    )
    if not line_items:
        findings = claim.get("findings")
        if isinstance(findings, list):
            for f in findings:
                if isinstance(f, dict) and isinstance(f.get("line_items"), list):
                    line_items = f["line_items"]
                    break
    norm_items: List[Dict[str, Any]] = []
    for item in line_items:
        if not isinstance(item, dict):
            continue
        norm_items.append(
            {
                "line": item.get("line"),
                "code": item.get("code"),
                "modifiers": item.get("modifiers"),
                "units": item.get("units"),
                "billed_cents": item.get("billed_cents"),
                "benchmark_cents": item.get("benchmark_cents"),
            }
        )
    norm_items.sort(key=lambda i: (i.get("line"), i.get("code"), i.get("modifiers")))
    fields["line_items"] = norm_items

    # COB loop – order-normalized
    cob = claim.get("claim_summary", {}).get("cob_loop_2430") or claim.get("cob_loop_2430")
    if isinstance(cob, dict):
        fields["cob_loop_2430"] = dict(sorted(cob.items()))
    else:
        fields["cob_loop_2430"] = cob

    return fields


def claim_fingerprint(claim: Dict[str, Any]) -> str:
    """SHA-256 over the canonical claim fields a mutation can touch."""
    return hashlib.sha256(
        json.dumps(_canonical_claim_fields(claim), sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()


# ---------------------------------------------------------------------------
# Mutation application (deterministic, returns a copy)
# ---------------------------------------------------------------------------


def _parse_date(value: Any) -> Optional[date]:
    if isinstance(value, date):
        return value
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, str):
        for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%d-%m-%Y"):
            try:
                return datetime.strptime(value, fmt).date()
            except ValueError:
                continue
    return None


def _iso(d: Optional[date]) -> Optional[str]:
    return d.isoformat() if d is not None else None


def apply_mutation(claim: Dict[str, Any], mutation: Mutation) -> Dict[str, Any]:
    """Return a *new* claim dict with the mutation applied (deep copy).

    Never mutates the input.  Unknown mutation_type raises ValueError.
    """
    mutated = copy.deepcopy(claim)
    mtype = mutation.mutation_type

    if mtype == "date_shift":
        days = int(mutation.value)
        # Shift the top-level service_date and claim_summary dos window.
        sd = _parse_date(mutated.get("service_date"))
        if sd is not None:
            mutated["service_date"] = _iso(sd + timedelta(days=days))
        cs = mutated.get("claim_summary")
        if isinstance(cs, dict):
            for key in ("dos_start", "dos_end"):
                d = _parse_date(cs.get(key))
                if d is not None:
                    cs[key] = _iso(d + timedelta(days=days))

    elif mtype == "modifier_change":
        new_mod = str(mutation.value)
        line_items = _find_line_items(mutated)
        target = mutation.target.strip()
        applied = False
        for item in line_items:
            if not isinstance(item, dict):
                continue
            # target can be a line number ("line:2") or a code match ("code:99214")
            match = False
            if target.startswith("line:"):
                match = str(item.get("line")) == target.split(":", 1)[1]
            elif target.startswith("code:"):
                match = str(item.get("code")) == target.split(":", 1)[1]
            elif target == "*":
                match = True
            if match:
                item["modifiers"] = new_mod
                applied = True
        if not applied and line_items:
            # Apply to the first line item as a default target.
            line_items[0]["modifiers"] = new_mod

    elif mtype == "unit_change":
        new_units = int(mutation.value)
        line_items = _find_line_items(mutated)
        target = mutation.target.strip()
        applied = False
        for item in line_items:
            if not isinstance(item, dict):
                continue
            match = False
            if target.startswith("line:"):
                match = str(item.get("line")) == target.split(":", 1)[1]
            elif target.startswith("code:"):
                match = str(item.get("code")) == target.split(":", 1)[1]
            elif target == "*":
                match = True
            if match:
                item["units"] = new_units
                applied = True
        if not applied and line_items:
            line_items[0]["units"] = new_units

    elif mtype == "cob_reorder":
        # Swap the COB primary/secondary paid/write-off values to simulate
        # a reversed crossover loop, preserving internal consistency.
        cs = mutated.get("claim_summary")
        if isinstance(cs, dict):
            cob = cs.get("cob_loop_2430")
            if isinstance(cob, dict):
                svd = cob.get("svd_primary_paid_cents")
                co45 = cob.get("cas_co_45_cents")
                pr2 = cob.get("cas_pr_2_cents")
                cob["svd_primary_paid_cents"] = pr2 if pr2 is not None else svd
                cob["cas_pr_2_cents"] = svd if svd is not None else pr2
                cob["unreconciled_delta_cents"] = 0

    elif mtype == "amount_scale":
        factor = float(mutation.value)
        # Only scale fields that are actually present; do not invent fields
        # that were absent (e.g. multiline fixtures use claim_summary.*_cents,
        # not top-level billed_amount/allowed_amount/paid_amount).
        for key in ("billed_amount", "allowed_amount", "paid_amount"):
            if key in mutated and mutated[key] is not None:
                mutated[key] = int(mutated[key] * factor)
        cs = mutated.get("claim_summary")
        if isinstance(cs, dict):
            for key in ("billed_cents", "allowed_cents", "paid_cents"):
                if key in cs and cs[key] is not None and isinstance(cs[key], (int, float)):
                    cs[key] = int(cs[key] * factor)

    else:
        raise ValueError(f"Unknown mutation type: {mtype!r}")

    return mutated


def _find_line_items(claim: Dict[str, Any]) -> List[Dict[str, Any]]:
    cs = claim.get("claim_summary")
    if isinstance(cs, dict) and isinstance(cs.get("line_items"), list):
        return cs["line_items"]
    if isinstance(claim.get("line_items"), list):
        return claim["line_items"]
    findings = claim.get("findings")
    if isinstance(findings, list):
        for f in findings:
            if isinstance(f, dict) and isinstance(f.get("line_items"), list):
                return f["line_items"]
    return []


# ---------------------------------------------------------------------------
# Verdict computation
# ---------------------------------------------------------------------------


def _violations_from_report(report) -> List[Tuple[str, str, str]]:
    return [(v.rule_name, v.severity, v.message) for v in report.violations]


def compute_verdict(claim: Dict[str, Any], engine: AuditEngine) -> Verdict:
    """Compute the canonical verdict for a claim using the given engine.

    Normalizes the claim so ClaimRecord.from_raw_json accepts it: if the
    top-level ``service_date`` is absent but ``claim_summary.dos_start`` is
    present (as in the multiline/COB fixtures), copy it over.  The raw claim
    is never mutated.
    """
    normalized = copy.deepcopy(claim)
    if not normalized.get("service_date"):
        cs = normalized.get("claim_summary")
        if isinstance(cs, dict) and cs.get("dos_start"):
            normalized["service_date"] = cs["dos_start"]
    record = ClaimRecord.from_raw_json(normalized)
    report = engine.audit(record)
    return Verdict(
        record_id=str(claim.get("record_id", "")),
        violations=_violations_from_report(report),
        claim_fingerprint=claim_fingerprint(claim),
    )


# ---------------------------------------------------------------------------
# Reasons registry
# ---------------------------------------------------------------------------


def load_reasons(path: Path | str) -> Dict[str, str]:
    """Load the mutation-gauntlet reasons registry.

    Accepts either a flat {mutation_id: reason} dict or a wrapper object with
    a ``reasons`` key containing that mapping.  Returns {mutation_id: reason}.
    Missing/invalid file → empty dict.
    """
    p = Path(path)
    if not p.is_file():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    if not isinstance(data, dict):
        return {}
    inner = data.get("reasons", data) if isinstance(data.get("reasons"), dict) else data
    return {str(k): str(v) for k, v in inner.items() if isinstance(v, str)}


def reason_for(mutation_id: str, reasons: Dict[str, str]) -> Optional[str]:
    return reasons.get(mutation_id)


# ---------------------------------------------------------------------------
# Gauntlet runner
# ---------------------------------------------------------------------------


@dataclass
class GauntletReport:
    """Full gauntlet run report."""

    schema_version: str = "1.0.0"
    kind: str = "mutation_gauntlet_report"
    baseline_fingerprint: str = ""
    mutations_run: int = 0
    changed_count: int = 0
    unexplained_count: int = 0
    explained_count: int = 0
    stable_count: int = 0
    results: List[MutationResult] = field(default_factory=list)

    @property
    def ci_pass(self) -> bool:
        return self.unexplained_count == 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "kind": self.kind,
            "baseline_fingerprint": self.baseline_fingerprint,
            "mutations_run": self.mutations_run,
            "changed_count": self.changed_count,
            "unexplained_count": self.unexplained_count,
            "explained_count": self.explained_count,
            "stable_count": self.stable_count,
            "ci_pass": self.ci_pass,
            "results": [
                {
                    "mutation_id": r.mutation.mutation_id,
                    "mutation_type": r.mutation.mutation_type,
                    "target": r.mutation.target,
                    "applies_to": r.mutation.applies_to,
                    "changed": r.changed,
                    "reason": r.reason,
                    "unexplained": r.unexplained_change,
                    "baseline_violation_count": len(r.baseline_verdict.violations),
                    "mutated_violation_count": len(r.mutated_verdict.violations),
                }
                for r in self.results
            ],
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, sort_keys=True, indent=2)

    def to_markdown(self) -> str:
        lines: List[str] = []
        lines.append("# Mutation Gauntlet Report (Item 4)")
        lines.append("")
        lines.append(f"- **Mutations run:** {self.mutations_run}")
        lines.append(f"- **Stable (no verdict change):** {self.stable_count}")
        lines.append(f"- **Changed (explained):** {self.explained_count}")
        lines.append(f"- **Changed (unexplained → CI fail):** {self.unexplained_count}")
        lines.append(f"- **CI pass:** {self.ci_pass}")
        lines.append("")
        lines.append("## Results")
        lines.append("")
        if not self.results:
            lines.append("- (no mutations run)")
        for r in self.results:
            status = "UNEXPLAINED" if r.unexplained_change else ("explained" if r.changed else "stable")
            lines.append(f"- **{r.mutation.mutation_id}** — {status}")
            lines.append(f"  - type: {r.mutation.mutation_type}, target: {r.mutation.target}")
            lines.append(
                f"  - violations: {r.baseline_violation_count} → {r.mutated_violation_count}"
            )
            if r.reason:
                lines.append(f"  - reason: {r.reason}")
            if r.unexplained_change:
                lines.append(
                    f"  - baseline: {r.baseline_verdict.violations}"
                )
                lines.append(
                    f"  - mutated:  {r.mutated_verdict.violations}"
                )
        lines.append("")
        lines.append(
            "> CI fails when any mutation changes the verdict without a recorded "
            "> reason in the mutation-gauntlet reasons registry."
        )
        return "\n".join(lines)


def run_gauntlet(
    claims: List[Dict[str, Any]],
    mutations: List[Mutation],
    reasons: Dict[str, str],
    engine: AuditEngine | None = None,
    coverage_map: CoverageMap | None = None,
) -> GauntletReport:
    """Run the mutation gauntlet.

    For each claim, compute the baseline verdict, then apply every mutation
    targeting that claim and compare.  Returns a GauntletReport.
    """
    if engine is None:
        engine = AuditEngine(INITIAL_RULE_BENCHMARK, coverage_map=coverage_map)

    report = GauntletReport()
    claims_by_id: Dict[str, Dict[str, Any]] = {}
    for claim in claims:
        rid = str(claim.get("record_id", ""))
        claims_by_id[rid] = claim

    # Baseline verdicts (one per claim).
    baselines: Dict[str, Verdict] = {}
    for rid, claim in claims_by_id.items():
        baselines[rid] = compute_verdict(claim, engine)
    # Use the first claim's fingerprint as the report baseline fingerprint.
    if baselines:
        report.baseline_fingerprint = next(iter(baselines.values())).claim_fingerprint

    for mutation in mutations:
        rid = mutation.applies_to
        claim = claims_by_id.get(rid)
        if claim is None:
            continue
        baseline = baselines[rid]
        mutated_claim = apply_mutation(claim, mutation)
        mutated_verdict = compute_verdict(mutated_claim, engine)
        changed = baseline.as_tuple() != mutated_verdict.as_tuple()
        reason = reason_for(mutation.mutation_id, reasons)
        result = MutationResult(
            mutation=mutation,
            baseline_verdict=baseline,
            mutated_verdict=mutated_verdict,
            changed=changed,
            reason=reason,
        )
        report.results.append(result)
        report.mutations_run += 1
        if changed:
            report.changed_count += 1
            if reason:
                report.explained_count += 1
            else:
                report.unexplained_count += 1
        else:
            report.stable_count += 1

    return report


def gauntlet_from_files(
    claim_files: List[Path | str],
    mutations_file: Path | str,
    reasons_file: Path | str,
    engine: AuditEngine | None = None,
    coverage_map: CoverageMap | None = None,
) -> GauntletReport:
    """Load claims, mutations, and reasons from files and run the gauntlet."""
    claims: List[Dict[str, Any]] = []
    for cf in claim_files:
        data = json.loads(Path(cf).read_text(encoding="utf-8"))
        if isinstance(data, list):
            claims.extend(data)
        else:
            claims.append(data)

    mut_data = json.loads(Path(mutations_file).read_text(encoding="utf-8"))
    if isinstance(mut_data, dict):
        mut_list = mut_data.get("mutations", [])
    else:
        mut_list = mut_data
    mutations: List[Mutation] = []
    for entry in mut_list:
        mutations.append(
            Mutation(
                mutation_id=str(entry["mutation_id"]),
                mutation_type=str(entry["mutation_type"]),
                target=str(entry.get("target", "")),
                value=entry.get("value"),
                applies_to=str(entry["applies_to"]),
            )
        )

    reasons = load_reasons(reasons_file)
    return run_gauntlet(claims, mutations, reasons, engine=engine, coverage_map=coverage_map)


# ---------------------------------------------------------------------------
# CLI smoke test
# ---------------------------------------------------------------------------


def _cli_main() -> None:
    import sys

    if len(sys.argv) < 3:
        print(
            "Usage: python -m src.mutation_gauntlet <claim_file> <mutations_file> [reasons_file]"
        )
        sys.exit(2)
    claim_file = Path(sys.argv[1])
    mutations_file = Path(sys.argv[2])
    reasons_file = Path(sys.argv[3]) if len(sys.argv) > 3 else None
    report = gauntlet_from_files([claim_file], mutations_file, reasons_file or Path("/dev/null"))
    print(report.to_markdown())
    sys.exit(0 if report.ci_pass else 1)


if __name__ == "__main__":
    _cli_main()
