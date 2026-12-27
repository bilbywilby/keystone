# ==============================================================================
# Health/src/time_machine.py
# Time-machine audit: historical vs current rules/rates (Item 2)
# ------------------------------------------------------------------------------
# Purpose:
#   Audit a claim under the rule/rate revision in force on its service date
#   (historical), then re-audit under the current revision, and show what
#   would differ today.  This defeats temporal/versioning blindness: a claim
#   from 2022 is judged by 2022 rules, not 2027 rates, and the delta is made
#   explicit for the analyst.
#
# Design:
#   - Benchmark versions live in Health/benchmarks/versions/*.json, each with
#     version_id + effective_start/effective_end windows.
#   - select_benchmark() picks the revision whose window contains the service
#     date (Item 2 logic in audit_engine.py).
#   - The time machine runs the engine twice (historical + current) and diffs
#     the two AuditReports (added/removed/severity-changed violations).
#
# Zero-dependency stdlib-only.  No PII; receipts carry no timestamps.
#
# Run / verify:
#   python3 -m compileall -q Health/src/time_machine.py
#   python3 -m unittest Health.tests.test_time_machine -v
# ==============================================================================
#!/usr/bin/env python3
"""Time-machine audit: historical vs current rules/rates."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any, Dict, Optional

from src.audit_engine import (
    AuditEngine,
    AuditReport,
    RuleBenchmark,
    diff_reports,
    load_benchmark,
    load_benchmark_versions,
    select_benchmark,
)
from src.schema import ClaimRecord


class TimeMachineResult:
    """Outcome of a time-machine audit comparison."""

    def __init__(
        self,
        record: ClaimRecord,
        service_date: date,
        historical_benchmark: RuleBenchmark,
        current_benchmark: RuleBenchmark,
        historical_report: AuditReport,
        current_report: AuditReport,
    ) -> None:
        self.record = record
        self.service_date = service_date
        self.historical_benchmark = historical_benchmark
        self.current_benchmark = current_benchmark
        self.historical_report = historical_report
        self.current_report = current_report
        self.diff = diff_reports(historical_report, current_report)

    @property
    def changed(self) -> bool:
        return bool(
            self.diff["added"]
            or self.diff["removed"]
            or self.diff["severity_changed"]
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "schema_version": "1.0.0",
            "kind": "time_machine_audit",
            "record_id": self.record.record_id,
            "service_date": self.service_date.isoformat(),
            "historical": {
                "version_id": self.historical_benchmark.version_id,
                "effective_start": (
                    self.historical_benchmark.effective_start.isoformat()
                    if self.historical_benchmark.effective_start
                    else None
                ),
                "effective_end": (
                    self.historical_benchmark.effective_end.isoformat()
                    if self.historical_benchmark.effective_end
                    else None
                ),
                "flagged_count": self.historical_report.flagged_count(),
                "high_severity_count": self.historical_report.high_severity_count(),
                "summary": self.historical_report.summary,
                "violations": [
                    {
                        "rule_name": v.rule_name,
                        "severity": v.severity,
                        "message": v.message,
                        "claim_field": v.claim_field,
                    }
                    for v in self.historical_report.violations
                ],
                "receipt": {
                    "input_hash": self.historical_report.receipt.input_hash
                    if self.historical_report.receipt
                    else None,
                    "rule_version": self.historical_report.receipt.rule_version
                    if self.historical_report.receipt
                    else None,
                    "rate_table_hash": self.historical_report.receipt.rate_table_hash
                    if self.historical_report.receipt
                    else None,
                    "commit": self.historical_report.receipt.commit
                    if self.historical_report.receipt
                    else None,
                },
            },
            "current": {
                "version_id": self.current_benchmark.version_id,
                "effective_start": (
                    self.current_benchmark.effective_start.isoformat()
                    if self.current_benchmark.effective_start
                    else None
                ),
                "effective_end": (
                    self.current_benchmark.effective_end.isoformat()
                    if self.current_benchmark.effective_end
                    else None
                ),
                "flagged_count": self.current_report.flagged_count(),
                "high_severity_count": self.current_report.high_severity_count(),
                "summary": self.current_report.summary,
                "violations": [
                    {
                        "rule_name": v.rule_name,
                        "severity": v.severity,
                        "message": v.message,
                        "claim_field": v.claim_field,
                    }
                    for v in self.current_report.violations
                ],
                "receipt": {
                    "input_hash": self.current_report.receipt.input_hash
                    if self.current_report.receipt
                    else None,
                    "rule_version": self.current_report.receipt.rule_version
                    if self.current_report.receipt
                    else None,
                    "rate_table_hash": self.current_report.receipt.rate_table_hash
                    if self.current_report.receipt
                    else None,
                    "commit": self.current_report.receipt.commit
                    if self.current_report.receipt
                    else None,
                },
            },
            "diff": self.diff,
            "changed": self.changed,
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, sort_keys=True, indent=2)

    def to_markdown(self) -> str:
        lines: list[str] = []
        lines.append("# Time-Machine Audit: Historical vs Current Rules")
        lines.append("")
        lines.append(f"- **Record ID:** `{self.record.record_id}`")
        lines.append(f"- **Service date:** `{self.service_date.isoformat()}`")
        lines.append("")
        lines.append("## Historical Benchmark (in force on service date)")
        lines.append("")
        h = self.to_dict()["historical"]
        lines.append(f"- **Version:** `{h['version_id']}`")
        lines.append(
            f"- **Effective window:** `{h['effective_start']}` to `{h['effective_end'] or 'present'}`"
        )
        lines.append(f"- **Flagged count:** {h['flagged_count']}")
        lines.append(f"- **High severity:** {h['high_severity_count']}")
        lines.append(f"- **Summary:** {h['summary']}")
        lines.append("")
        lines.append("## Current Benchmark (today's rules/rates)")
        lines.append("")
        c = self.to_dict()["current"]
        lines.append(f"- **Version:** `{c['version_id']}`")
        lines.append(
            f"- **Effective window:** `{c['effective_start']}` to `{c['effective_end'] or 'present'}`"
        )
        lines.append(f"- **Flagged count:** {c['flagged_count']}")
        lines.append(f"- **High severity:** {c['high_severity_count']}")
        lines.append(f"- **Summary:** {c['summary']}")
        lines.append("")
        lines.append("## Diff: What Would Differ Today?")
        lines.append("")
        d = self.diff
        if not self.changed:
            lines.append("No change — the claim audits identically under historical and current rules.")
        else:
            if d["added"]:
                lines.append("### Added under current rules")
                for v in d["added"]:
                    lines.append(
                        f"- **[{v['severity'].upper()}] {v['rule_name']}**: {v['message']}"
                        + (f" (field: `{v['claim_field']}`)" if v.get("claim_field") else "")
                    )
                lines.append("")
            if d["removed"]:
                lines.append("### No longer flagged under current rules")
                for v in d["removed"]:
                    lines.append(
                        f"- **[{v['severity'].upper()}] {v['rule_name']}**: {v['message']}"
                        + (f" (field: `{v['claim_field']}`)" if v.get("claim_field") else "")
                    )
                lines.append("")
            if d["severity_changed"]:
                lines.append("### Severity changes")
                for sc in d["severity_changed"]:
                    lines.append(
                        f"- `{sc['rule_name']}`: {sc['historical_severity']} → {sc['current_severity']}"
                        f" — {sc['message']}"
                    )
                lines.append("")
        lines.append("## Receipts (deterministic, PII-free)")
        lines.append("")
        lines.append("### Historical")
        hr = h["receipt"]
        lines.append(f"- **input_hash:** `{hr['input_hash']}`")
        lines.append(f"- **rule_version:** `{hr['rule_version']}`")
        lines.append(f"- **rate_table_hash:** `{hr['rate_table_hash']}`")
        lines.append(f"- **commit:** `{hr['commit']}`")
        lines.append("")
        lines.append("### Current")
        cr = c["receipt"]
        lines.append(f"- **input_hash:** `{cr['input_hash']}`")
        lines.append(f"- **rule_version:** `{cr['rule_version']}`")
        lines.append(f"- **rate_table_hash:** `{cr['rate_table_hash']}`")
        lines.append(f"- **commit:** `{cr['commit']}`")
        return "\n".join(lines)


def time_machine_audit(
    record: ClaimRecord,
    versions_dir: Path | str,
    current_benchmark: Optional[RuleBenchmark] = None,
) -> TimeMachineResult:
    """Audit ``record`` under the historical benchmark (in force on its
    service_date) and the current benchmark, then diff the two reports.

    Args:
        record: the sanitized claim record to audit
        versions_dir: directory containing versioned benchmark JSON files
        current_benchmark: explicit current benchmark; falls back to
            INITIAL_RULE_BENCHMARK
    """
    from src.audit_engine import INITIAL_RULE_BENCHMARK

    if current_benchmark is None:
        current_benchmark = INITIAL_RULE_BENCHMARK

    service_date = record.service_date
    directory = Path(versions_dir)
    versions = load_benchmark_versions(directory)
    historical_benchmark = select_benchmark(versions, service_date)

    # Locate the actual file for the selected version so the receipt can hash it.
    historical_path: Optional[Path] = None
    if versions:
        for path in sorted(directory.glob("*.json")):
            try:
                cand = load_benchmark(path)
            except (json.JSONDecodeError, OSError, ValueError):
                continue
            if cand.version_id == historical_benchmark.version_id:
                historical_path = path
                break

    historical_engine = AuditEngine(
        historical_benchmark, benchmark_path=historical_path
    )
    current_engine = AuditEngine(current_benchmark)

    historical_report = historical_engine.audit(record)
    current_report = current_engine.audit(record)

    return TimeMachineResult(
        record=record,
        service_date=service_date,
        historical_benchmark=historical_benchmark,
        current_benchmark=current_benchmark,
        historical_report=historical_report,
        current_report=current_report,
    )


def audit_claim_historical(
    claim_path: Path,
    versions_dir: Path | str,
    current_benchmark_path: Optional[Path] = None,
) -> TimeMachineResult:
    """Convenience: load a claim JSON, run the time-machine audit, return result."""
    raw = json.loads(claim_path.read_text(encoding="utf-8"))
    if isinstance(raw, list):
        if not raw:
            raise ValueError("Empty JSON array")
        raw = raw[0]
    if not isinstance(raw, dict):
        raise TypeError(f"Expected JSON object or array, got {type(raw).__name__}")
    record = ClaimRecord.from_raw_json(raw)

    current_benchmark: Optional[RuleBenchmark] = None
    if current_benchmark_path is not None:
        current_benchmark = load_benchmark(current_benchmark_path)

    return time_machine_audit(record, versions_dir, current_benchmark=current_benchmark)
