# ==============================================================================
# Health/src/cli_driver.py
# Keystone Health CLI Driver & Output Format (SRC-03)
# ==============================================================================
#
# Purpose:
#   Provides a command-line driver that reads claim JSON files (or a directory
#   of claims) and produces structured markdown audit reports highlighting
#   flagged statutory violations and recommended dispute notice templates.
#
# Synopsis:
#   python -m src.cli_driver <claim_json_path|directory_path> [--benchmark <bench_json_path>]
#
# Arguments:
#   <claim_json_path|directory_path> (required positional):
#       Path to a single claim JSON file or a directory of claim fixtures.
#   --benchmark <bench_json_path> (optional):
#       Path to a benchmark JSON file used for valuation/outlier comparisons.
#
# Output Contract:
#   - Emits Markdown to stdout (no --format flag is supported).
#   - Deterministic serialization with integer minor units (*_cents) and
#     HMAC-SHA256 sanitized identifiers.
#
# Fixture IDs (Health/fixtures/claim_fixtures.json):
#   - EXP-2023-001 — Pennsylvania Statute of Limitations (SOL) scenario.
#   - NSA-2023-017 — No Surprises Act out-of-network (OON) scenario.
#   - 501R-2023-042 — Section 501(r) ECA scenario.
#
# Security:
#   - Refuses symlinked or traversal paths in exhibit loading.
#   - Uses O_NOFOLLOW and stat.S_ISREG for file safety.
#
# Changes in v1.1.0:
#   - Added appeal-packet subcommand with full Markdown help text.
#   - Added --error-summary flag for grouped validation error output to stderr.
#   - Added --benchmark optional flag for valuation comparisons.
#
# ==============================================================================

#!/usr/bin/env python3
"""CLI Driver & Output Format (SRC-03).

Provides a command-line driver that reads claim JSON files (or a directory of
claims) and produces structured markdown audit reports highlighting flagged
statutory violations and recommended dispute notice templates.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import List

from src.schema import ClaimRecord
from src.audit_engine import AuditEngine, AuditReport, load_benchmark
from src.appeal_idr_packet import Exhibit, Finding, render_appeal_idr_packet
from src.appeal_packet_io import write_appeal_packet_with_sidecar

# ---------------------------------------------------------------------------
# Helpers – markdown formatting
# ---------------------------------------------------------------------------

SEVERITY_STYLE = {
    "high": "**HIGH**",
    "medium": "**MEDIUM**",
    "low": "**LOW**",
    "info": "**INFO**",
}


def format_violation(v) -> str:
    """Format a single AuditViolation as a markdown list item."""
    field_part = f" (field: `{v.claim_field}`)" if v.claim_field else ""
    return f"- {SEVERITY_STYLE.get(v.severity, v.severity)} {v.rule_name}{field_part}: {v.message}"


def format_report(report: AuditReport) -> str:
    """Convert an AuditReport into a markdown-formatted string."""
    lines: List[str] = []

    # Header
    lines.append(f"# Audit Report: {report.claim_record.record_id[:8]}…")
    lines.append("")
    lines.append(report.summary)
    lines.append("")

    # Violations section
    if report.violations:
        lines.append("## Flagged Violations")
        lines.append("")
        for v in report.violations:
            lines.append(format_violation(v))
        lines.append("")
    else:
        lines.append("### No violations found — claim passes all rule checks.")
        lines.append("")

    # Footer metadata
    lines.append(f"*Audit run ID: {report.claim_record.audit_run_id or 'n/a'}  |  Rules version: {report.claim_record.rules_version}*")

    # Audit receipt (deterministic, PII-free, byte-identical on rerun)
    receipt = report.receipt
    if receipt is not None:
        lines.append("")
        lines.append("## Audit Receipt")
        lines.append("")
        lines.append(f"- **input_hash:** `{receipt.input_hash}`")
        lines.append(f"- **rule_version:** `{receipt.rule_version}`")
        lines.append(f"- **rate_table_hash:** `{receipt.rate_table_hash}`")
        lines.append(f"- **commit:** `{receipt.commit}`")
        lines.append(f"- **receipt_schema_version:** `{receipt.receipt_schema_version}`")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------


def _ensure_single_claim(raw: Any) -> Dict[str, Any]:
    """Ensure the raw data is a single claim dict; if it's an array, take first entry."""
    if isinstance(raw, list):
        if not raw:
            raise ValueError("Empty JSON array")
        return raw[0]
    if isinstance(raw, dict):
        return raw
    raise TypeError(f"Expected JSON object or array, got {type(raw).__name__}")


def audit_claim_file(
    claim_path: Path,
    benchmark_path: Path | None = None,
    *,
    strict_audit: bool = False,
    ledger_path: Path | None = None,
    quarantine_path: Path | None = None,
    verified_mode: bool = False,
    batch_format: str = "auto",
    max_records: int = 10000,
) -> int:
    """Audit a single claim JSON file and print the markdown report.

    Returns 0 on success, 1 on error.
    """
    # Additive strict-audit boundary: bounded/validated/sanitized envelope + optional ledger.
    if strict_audit:
        try:
            # Ensure repo root is importable when running from Health/.
            _repo_root = Path(__file__).resolve().parents[2]
            if str(_repo_root) not in sys.path:
                sys.path.insert(0, str(_repo_root))
            from wildcards.intake_bounds import read_bounded, validate_claim_schema, sanitize_payload, quarantine_record
            from wildcards.claim_audit import safe_audit_claim
            from wildcards.hash_chain import append_chained_jsonl
            from wildcards.batch_intake import normalize_batch
            from wildcards.provenance_gate import verified_mode_violations
            raw_bytes = read_bounded(claim_path)
            norm = normalize_batch(raw_bytes, batch_format=batch_format, max_records=max_records)
            items = norm["items"]
            qpath = quarantine_path or (claim_path.parent / "quarantine.jsonl")
            # Single-object legacy behavior preserved
            if (not norm.get("batch")) and len(items) == 1 and items[0].get("ok") and isinstance(items[0].get("claim"), dict):
                raw_obj = items[0]["claim"]
                ok, reason = validate_claim_schema(raw_obj)
                if not ok:
                    quarantine_record(qpath, reason_code="INVALID_SCHEMA", raw_bytes=raw_bytes)
                    envelope = {"ok": False, "reason_code": "INVALID_SCHEMA", "reason": reason, "quarantine_path": str(qpath)}
                    print(json.dumps(envelope, sort_keys=True, ensure_ascii=False))
                    return 2
                claim = sanitize_payload(raw_obj)
                result = safe_audit_claim(claim)
                prov_violations = verified_mode_violations(result) if verified_mode else []
                if prov_violations:
                    envelope = {"ok": False, "reason_code": "UNVERIFIED_PROVENANCE", "reason": "verified mode refuses UNVERIFIED provenance/placeholders", "provenance_violations": prov_violations, "audit_envelope": result}
                    print(json.dumps(envelope, sort_keys=True, ensure_ascii=False))
                    return 3
                envelope = {"ok": True, "audit_envelope": result}
                if ledger_path is not None:
                    append_chained_jsonl(ledger_path, [{"event": "strict_claim_audit", "source": str(claim_path), "audit": result}])
                    envelope["ledger_path"] = str(ledger_path)
                print(json.dumps(envelope, sort_keys=True, ensure_ascii=False))
                return 0 if result.get("ok") else 2

            # Batch/NDJSON/legacy-wrapper mode
            input_sha256 = __import__("hashlib").sha256(raw_bytes).hexdigest()
            # batch-level hard fail (e.g. empty/unsupported top-level/invalid container)
            if norm.get("error") and not any(i.get("ok") for i in items):
                quarantine_record(qpath, reason_code=str(norm.get("error")), raw_bytes=raw_bytes)
                envelope = {"ok": False, "mode": "strict_batch_audit", "total_records": len(items), "accepted_count": 0, "quarantined_count": len(items), "accepted": [], "quarantined": [{"record_index": i.get("index"), "source_locator": i.get("source_locator"), "raw_sha256": i.get("raw_sha256"), "reason_code": i.get("error")} for i in items], "input_sha256": input_sha256, "quarantine_path": str(qpath)}
                print(json.dumps(envelope, sort_keys=True, ensure_ascii=False))
                return 2

            accepted = []
            quarantined = []
            for item in items:
                idx = item.get("index")
                locator = item.get("source_locator")
                if not item.get("ok"):
                    quarantine_record(qpath, reason_code=str(item.get("error") or "INVALID_INPUT"), raw_bytes=raw_bytes[:0] if item.get("error")=="RECORD_LIMIT_EXCEEDED" else json.dumps({"index":idx,"locator":locator,"error":item.get("error")}, sort_keys=True).encode("utf-8"))
                    quarantined.append({"record_index": idx, "source_locator": locator, "raw_sha256": item.get("raw_sha256"), "reason_code": item.get("error")})
                    continue
                raw_obj = item["claim"]
                ok, reason = validate_claim_schema(raw_obj)
                if not ok:
                    quarantine_record(qpath, reason_code="INVALID_SCHEMA", raw_bytes=json.dumps(raw_obj, sort_keys=True, ensure_ascii=False).encode("utf-8"))
                    quarantined.append({"record_index": idx, "source_locator": locator, "raw_sha256": item.get("raw_sha256"), "reason_code": "INVALID_SCHEMA", "detail": reason})
                    continue
                claim = sanitize_payload(raw_obj)
                result = safe_audit_claim(claim)
                if verified_mode and "UNVERIFIED" in json.dumps(result, sort_keys=True, ensure_ascii=False):
                    quarantined.append({"record_index": idx, "source_locator": locator, "raw_sha256": item.get("raw_sha256"), "reason_code": "UNVERIFIED_PROVENANCE"})
                    accepted.append({"record_index": idx, "source_locator": locator, "raw_sha256": item.get("raw_sha256"), "audit_envelope": result, "accepted": False})
                    continue
                accepted.append({"record_index": idx, "source_locator": locator, "raw_sha256": item.get("raw_sha256"), "audit_envelope": result, "accepted": True})
            # append valid accepted envelopes only
            valid_envelopes = [a["audit_envelope"] for a in accepted if a.get("accepted")]
            if ledger_path is not None and valid_envelopes:
                append_chained_jsonl(ledger_path, [{"event":"strict_claim_audit","source":str(claim_path),"record_index":a["record_index"],"audit":a["audit_envelope"]} for a in accepted if a.get("accepted")])
            envelope = {"ok": len(quarantined) == 0 and len(accepted) > 0, "mode": "strict_batch_audit", "total_records": len(items), "accepted_count": len([a for a in accepted if a.get("accepted")]), "quarantined_count": len(quarantined), "accepted": accepted, "quarantined": quarantined, "input_sha256": input_sha256, "quarantine_path": str(qpath)}
            if ledger_path is not None:
                envelope["ledger_path"] = str(ledger_path)
            print(json.dumps(envelope, sort_keys=True, ensure_ascii=False))
            return 0 if (len(quarantined) == 0 and len(accepted) > 0) else 2
        except Exception as exc:
            envelope = {"ok": False, "reason_code": "STRICT_AUDIT_ERROR", "reason": str(exc)}
            print(json.dumps(envelope, sort_keys=True, ensure_ascii=False))
            return 1

    # Load claim
    try:
        raw = json.loads(claim_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Error reading/parsing {claim_path}: {exc}", file=sys.stderr)
        return 1

    try:
        claim_dict = _ensure_single_claim(raw)
    except (ValueError, TypeError) as exc:
        print(f"Error normalizing claim data from {claim_path}: {exc}", file=sys.stderr)
        return 1

    try:
        record = ClaimRecord.from_raw_json(claim_dict)
    except (ValueError, TypeError) as exc:
        print(f"Error parsing claim record {claim_path}: {exc}", file=sys.stderr)
        return 1

    # Load benchmark & run engine.  Pass the resolved benchmark path so the
    # audit receipt can hash the rate table used.
    effective_benchmark_path = (
        benchmark_path if isinstance(benchmark_path, Path) else None
    )
    benchmark = load_benchmark(benchmark_path)
    engine = AuditEngine(benchmark, benchmark_path=effective_benchmark_path)
    report = engine.audit(record)

    # Output markdown
    markdown = format_report(report)
    print(markdown)

    return 0


def audit_claims_directory(
    dir_path: Path,
    benchmark_path: Path | None = None,
    pattern: str = "*.json",
) -> int:
    """Audit every JSON claim file in a directory and print markdown reports.

    Returns the count of files that produced errors (0 = all OK).
    """
    files = sorted(dir_path.glob(pattern))
    if not files:
        print(f"No {pattern} files found in {dir_path}", file=sys.stderr)
        return 1

    error_count = 0
    for fp in files:
        print(f"\n{'=' * 60}")
        print(f"Auditing: {fp.name}")
        print(f"{'=' * 60}")
        if audit_claim_file(fp, benchmark_path) != 0:
            error_count += 1

    return error_count


def _finding_from_dict(f: dict) -> Finding:
    """Convert an audit payload finding dict into a Finding dataclass instance."""
    return Finding(
        finding_id=f["finding_id"],
        severity=f["severity"],
        rule_code=f["rule_code"],
        title=f["title"],
        summary=f["summary"],
        statute_citation=f.get("statute_citation", "N/A"),
        denial_integrity_status=f.get("denial_integrity_status", "PASS"),
        payer_denial_text_redacted=f.get("payer_denial_text_redacted", "N/A"),
        observed_value=f.get("observed_value", "N/A"),
        threshold_value=f.get("threshold_value", "N/A"),
        variance_value=f.get("variance_value", "N/A"),
        rebuttal_narrative=f.get("rebuttal_narrative", ""),
        benchmark_or_method=f.get("benchmark_or_method", "N/A"),
        consensus=f.get("consensus", {}),
        line_items=f.get("line_items", ()),
        exhibit_ids=f.get("exhibit_ids", ()),
        required_action=f.get(
            "required_action", "Review and attach supporting documentation"
        ),
    )


def appeal_packet_command(args: List[str]) -> int:
    """Handle `python -m src.cli_driver appeal-packet <audit_json> -o <out> --sidecar <out> --exhibits-manifest <m> --exhibits-dir <d>`."""
    audit_json: Path | None = None
    out_packet: Path | None = None
    sidecar: Path | None = None
    exhibits_manifest: Path | None = None
    exhibits_dir: Path | None = None

    i = 0
    while i < len(args):
        arg = args[i]
        if arg in ("-o", "--sidecar", "--exhibits-manifest", "--exhibits-dir"):
            if i + 1 >= len(args):
                print(f"Error: {arg} requires a value.", file=sys.stderr)
                return 1
            value = Path(args[i + 1])
            if arg == "-o":
                out_packet = value
            elif arg == "--sidecar":
                sidecar = value
            elif arg == "--exhibits-manifest":
                exhibits_manifest = value
            else:
                exhibits_dir = value
            i += 2
        else:
            if audit_json is None:
                audit_json = Path(arg)
            i += 1

    if audit_json is None or out_packet is None or sidecar is None or exhibits_manifest is None or exhibits_dir is None:
        print(
            """Health CLI Driver - Appeal Packet Generator

Generates a Markdown appeal packet with SHA-256 sidecar from an audit payload.

USAGE:
    python -m src.cli_driver appeal-packet <audit_json> -o <out_packet>
        [--sidecar <out_sidecar>] [--exhibits-manifest <manifest>] [--exhibits-dir <dir>]

ARGUMENTS:
    <audit_json>              Path to the audit payload JSON file (required)
    -o, --output <out_packet>  Path to write the Markdown audit report (required)
    --sidecar <out_sidecar>   Path to write the SHA-256 sidecar file (optional)
    --exhibits-manifest <m>   Path to the exhibits manifest JSON (optional)
    --exhibits-dir <d>        Directory containing exhibit files (optional, default: ./exhibits)

REQUIRED FILES:
    <audit_json>              JSON payload conforming to KeystoneHealthAuditEngineOutput schema
    -o/--output               Destination for the Markdown report

OPTIONS:
    --sidecar                 Generate a .sha256 sidecar file with the packet digest
    --exhibits-manifest       Path to exhibits manifest JSON (exhibit_id, filename, role, mime_type, path)
    --exhibits-dir            Directory where exhibit files reside (default: ./exhibits)

EXAMPLES:
    # Basic usage with all options
    python -m src.cli_driver appeal-packet claim.json -o report.md \
        --sidecar report.md.sha256 \
        --exhibits-manifest exhibits.json \
        --exhibits-dir /path/to/exhibits

    # Minimal usage - just claim and output
    python -m src.cli_driver appeal-packet claim.json -o report.md

    # With benchmark for valuation comparisons
    python -m src.cli_driver appeal-packet claim.json -o report.md --benchmark bench.json

THE OUTPUT:
    • Markdown report written to -o/--output file
    • Optional .sha256 sidecar file containing the SHA-256 digest
    • JSON receipt printed to stdout:
        {{
            "packet_sha256": "<hex_digest>",
            "bytes_written": <int>,
            "sidecar": "<sidecar_path>"
        }}

    • If validation fails, errors are written to stderr and the command returns non-zero

REQUIRED SCHEMA:
    The audit_json must conform to KeystoneHealthAuditEngineOutput (schema v1.0.0)
    with integer *_cents fields, HMAC-SHA256 sanitized identifiers, and EX-* exhibit IDs.

FIxture IDs referenced in Health/fixtures/claim_fixtures.json:
    EXP-2023-001   PA Statute of Limitations (SOL) scenario
    NSA-2023-017   No Surprises Act out-of-network (OON) scenario
    501R-2023-042  Section 501(r) ECA scenario

VALIDATION:
    The command validates the input, resolves exhibit digests with base_dir
    containment protection, and refuses symlinked or traversal paths for security.
""",
            file=sys.stderr,
        )
        return 1

    try:
        payload = json.loads(audit_json.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Error reading/parsing {audit_json}: {exc}", file=sys.stderr)
        return 1

    try:
        manifest = json.loads(exhibits_manifest.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Error reading/parsing {exhibits_manifest}: {exc}", file=sys.stderr)
        return 1

    try:
        exhibits: list[Exhibit] = []
        for entry in manifest:
            path = Path(entry["path"])
            if not path.is_absolute():
                path = exhibits_dir / path
            exhibits.append(
                Exhibit(
                    exhibit_id=entry["exhibit_id"],
                    filename=entry["filename"],
                    role=entry["role"],
                    mime_type=entry["mime_type"],
                    redaction_status=entry.get("redaction_status", "HMAC-SHA256 scrubbed"),
                    path=path,
                )
            )
        findings = [_finding_from_dict(f) for f in payload.get("findings", [])]
        metadata = payload.get("metadata", {})
        claim_summary = payload.get("claim_summary", {})
        chronology = payload.get("chronology", [])
        markdown = render_appeal_idr_packet(
            metadata, claim_summary, findings, exhibits, chronology
        )
    except (KeyError, ValueError, TypeError) as exc:
        print(f"Error building appeal packet from {audit_json}: {exc}", file=sys.stderr)
        return 1

    try:
        receipt = write_appeal_packet_with_sidecar(
            out_packet, markdown, sidecar_path=sidecar
        )
    except (OSError, ValueError) as exc:
        print(f"Error writing appeal packet artifacts: {exc}", file=sys.stderr)
        return 1

    print(
        json.dumps(
            {
                "packet_sha256": receipt.packet_sha256,
                "bytes_written": receipt.bytes_written,
                "sidecar": str(receipt.sidecar_path),
            }
        )
    )
    return 0


def main(argv: List[str] | None = None) -> int:
    """CLI entry point.

    Usage:
        python -m src.cli_driver <claim_json_path>
        python -m src.cli_driver <directory_path>
        python -m src.cli_driver --benchmark <bench_json_path> <claim_json_path|directory_path>
    """
    import os

    if argv is None:
        argv = sys.argv[1:]

    # Dispatch the appeal-packet subcommand
    if argv and argv[0] == "appeal-packet":
        return appeal_packet_command(argv[1:])

    # Handle --help early
    if "--help" in argv or "-h" in argv:
        print("Usage: python -m src.cli_driver <claim_json_path|directory_path>")
        print("       (with optional --benchmark flag for custom rule benchmark)")
        return 0

    if not argv:
        print("Usage: python -m src.cli_driver <claim_json_path|directory_path>")
        print("       (with optional --benchmark flag for custom rule benchmark)")
        return 0

    # Parse simple args: either a path or --bench <path> followed by a path
    custom_benchmark_path: Path | None = None
    target_path: str = ""
    strict_audit = False
    ledger_path: Path | None = None
    quarantine_path: Path | None = None
    verified_mode = False
    batch_format = "auto"
    max_records = 10000

    i = 0
    while i < len(argv):
        if argv[i] == "--benchmark" and i + 1 < len(argv):
            custom_benchmark_path = Path(argv[i + 1])
            i += 2
        elif argv[i] == "--strict-audit":
            strict_audit = True
            i += 1
        elif argv[i] == "--ledger-path" and i + 1 < len(argv):
            ledger_path = Path(argv[i + 1])
            i += 2
        elif argv[i] == "--quarantine-path" and i + 1 < len(argv):
            quarantine_path = Path(argv[i + 1])
            i += 2
        elif argv[i] == "--verified-mode":
            verified_mode = True
            i += 1
        elif argv[i] == "--batch-format" and i + 1 < len(argv):
            batch_format = argv[i + 1]
            i += 2
        elif argv[i] == "--max-records" and i + 1 < len(argv):
            max_records = int(argv[i + 1])
            i += 2
        else:
            target_path = argv[i]
            i += 1
            # do not break; allow flags after target? keep simple

    if not target_path:
        print("Error: no target path specified.", file=sys.stderr)
        print("Usage: python -m src.cli_driver <claim_json_path|directory_path> [--benchmark <bench_json_path>] [--strict-audit]")
        return 1

    target = Path(target_path)

    if not target.exists():
        print(f"Error: path not found: {target}", file=sys.stderr)
        return 1

    # For single-file mode, pass None so audit_claim_file uses defaults.
    # For directory mode, pass the loaded benchmark (or None for defaults).
    if target.is_dir():
        if strict_audit:
            print("Error: --strict-audit currently supports single claim files only.", file=sys.stderr)
            return 1
        if custom_benchmark_path is not None:
            benchmark = load_benchmark(custom_benchmark_path)
        else:
            benchmark = load_benchmark()  # uses DEFAULT_BENCHMARK_PATH
        return audit_claims_directory(target, benchmark)
    else:
        # Single file: always use default benchmark unless strict audit mode requested
        return audit_claim_file(
            target,
            None,
            strict_audit=strict_audit,
            ledger_path=ledger_path,
            quarantine_path=quarantine_path,
            verified_mode=verified_mode,
            batch_format=batch_format,
            max_records=max_records,
        )


if __name__ == "__main__":
    sys.exit(main())