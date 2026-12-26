#!/usr/bin/env python3
"""Zero-dependency validator for PA public health statutory snapshot JSON files.

Purpose:
  Fail-closed checks for dated PA public-health briefing snapshots (MA/CHIP/Medicare/Pennie).
Use case:
  python3 scripts/validate_pa_snapshots.py briefings/pa-health-public --as-of 2026-12-26
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

PRIMARY_SOURCE_TYPES = frozenset(
    {
        "PRIMARY_STATUTE",
        "FEDERAL_REGULATION",
        "STATE_AGENCY",
        "EXCHANGE_AUTHORITY",
    }
)
ALLOWED_SOURCE_TYPES = PRIMARY_SOURCE_TYPES | {"SECONDARY_ANALYSIS"}
ALLOWED_PROGRAMS = frozenset({"MEDICAID_MA", "CHIP", "MEDICARE", "PENNIE"})
ALLOWED_RULE_LAYERS = frozenset(
    {"STATUTORY_AUTHORITY", "MUTABLE_THRESHOLD", "OPERATIONAL_WINDOW"}
)
ALLOWED_STATUSES = frozenset(
    {"PROPOSED", "FINALIZED", "ACTIVE", "HOLD_HARMLESS", "SUPERSEDED", "EXPIRED"}
)
ALLOWED_CLOCK_BASES = frozenset(
    {
        "NOTICE_DATE",
        "RECEIPT_DATE_PRESUMED_5D",
        "EFFECTIVE_DATE",
        "FINAL_DETERMINATION_DATE",
        "PLAN_DECISION_DATE",
        "NOT_APPLICABLE",
    }
)
ALLOWED_WINDOW_UNITS = frozenset({"HOURS", "DAYS", "MONTHS", "NONE"})
OFFICIAL_DOMAINS = (
    ".gov",
    ".pa.us",
    ".palegis.us",
    "pennie.com",
    "agency.pennie.com",
)
SNAPSHOT_ID_RE = re.compile(r"^[a-z]+-[0-9]{4}-[a-z0-9-]+$")
ISO_DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")


@dataclass(frozen=True)
class Finding:
    file: str
    snapshot_id: str
    code: str
    severity: str  # "ERROR" | "WARN"
    message: str


def _parse_iso_date(value: Any, field: str, findings: list[Finding], file_label: str, snap_id: str) -> date | None:
    if not isinstance(value, str) or not ISO_DATE_RE.match(value):
        findings.append(Finding(file_label, snap_id, "INVALID_DATE_FORMAT", "ERROR", f"{field} must be YYYY-MM-DD"))
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        findings.append(Finding(file_label, snap_id, "INVALID_DATE_VALUE", "ERROR", f"{field} is not a valid calendar date: {value}"))
        return None


def _host_allowed(url: str) -> bool:
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        return False
    host = parsed.hostname.lower().rstrip(".")
    return any(host == d.lstrip(".") or host.endswith(d) for d in OFFICIAL_DOMAINS)


def validate_snapshot(data: dict[str, Any], file_label: str, as_of: date, max_age_days: int, seen_ids: set[str]) -> list[Finding]:
    findings: list[Finding] = []
    snap_id = str(data.get("snapshot_id", "<missing>"))

    required = [
        "schema_version",
        "snapshot_id",
        "program",
        "rule_layer",
        "title",
        "jurisdiction",
        "effective_date",
        "status",
        "verified_date",
        "authority_citation",
        "source_urls",
        "parameters",
    ]
    for key in required:
        if key not in data:
            findings.append(Finding(file_label, snap_id, "MISSING_FIELD", "ERROR", f"Missing required field: {key}"))

    if data.get("schema_version") != "1.0.0":
        findings.append(Finding(file_label, snap_id, "BAD_SCHEMA_VERSION", "ERROR", "schema_version must be '1.0.0'"))

    if not isinstance(snap_id, str) or not SNAPSHOT_ID_RE.match(snap_id):
        findings.append(Finding(file_label, snap_id, "BAD_SNAPSHOT_ID", "ERROR", "snapshot_id must match ^[a-z]+-[0-9]{4}-[a-z0-9-]+$"))
    elif snap_id in seen_ids:
        findings.append(Finding(file_label, snap_id, "DUPLICATE_SNAPSHOT_ID", "ERROR", f"Duplicate snapshot_id: {snap_id}"))
    else:
        seen_ids.add(snap_id)

    program = data.get("program")
    if program not in ALLOWED_PROGRAMS:
        findings.append(Finding(file_label, snap_id, "BAD_PROGRAM", "ERROR", f"Unsupported program: {program}"))

    rule_layer = data.get("rule_layer")
    if rule_layer not in ALLOWED_RULE_LAYERS:
        findings.append(Finding(file_label, snap_id, "BAD_RULE_LAYER", "ERROR", f"Unsupported rule_layer: {rule_layer}"))

    status = data.get("status")
    if status not in ALLOWED_STATUSES:
        findings.append(Finding(file_label, snap_id, "BAD_STATUS", "ERROR", f"Unsupported status: {status}"))

    eff_date = _parse_iso_date(data.get("effective_date"), "effective_date", findings, file_label, snap_id)
    ver_date = _parse_iso_date(data.get("verified_date"), "verified_date", findings, file_label, snap_id)

    enf_raw = data.get("enforcement_start_date")
    exp_raw = data.get("expiration_date")
    enf_date = _parse_iso_date(enf_raw, "enforcement_start_date", findings, file_label, snap_id) if enf_raw is not None else None
    exp_date = _parse_iso_date(exp_raw, "expiration_date", findings, file_label, snap_id) if exp_raw is not None else None

    # Date ordering & hold-harmless checks
    if eff_date and enf_date and enf_date < eff_date:
        findings.append(Finding(file_label, snap_id, "DATE_ORDER_ENFORCEMENT", "ERROR", "enforcement_start_date precedes effective_date"))
    if eff_date and exp_date and exp_date < eff_date:
        findings.append(Finding(file_label, snap_id, "DATE_ORDER_EXPIRATION", "ERROR", "expiration_date precedes effective_date"))

    if status == "HOLD_HARMLESS":
        if enf_date is None or exp_date is None:
            findings.append(Finding(file_label, snap_id, "HOLD_HARMLESS_DATES_REQUIRED", "ERROR", "HOLD_HARMLESS requires enforcement_start_date and expiration_date"))
        elif exp_date >= enf_date:
            findings.append(Finding(file_label, snap_id, "HOLD_HARMLESS_OVERLAP", "ERROR", "expiration_date must precede enforcement_start_date"))

    if rule_layer == "OPERATIONAL_WINDOW" and exp_date is None:
        findings.append(Finding(file_label, snap_id, "WINDOW_EXPIRATION_REQUIRED", "ERROR", "OPERATIONAL_WINDOW requires expiration_date"))

    if ver_date and status in ("ACTIVE", "FINALIZED"):
        age_days = (as_of - ver_date).days
        if age_days > max_age_days:
            findings.append(Finding(file_label, snap_id, "STALE_VERIFICATION", "WARN", f"verified_date is {age_days} days old (> {max_age_days})"))

    # Source URLs & primary authority gate
    sources = data.get("source_urls")
    if not isinstance(sources, list) or not sources:
        findings.append(Finding(file_label, snap_id, "MISSING_SOURCES", "ERROR", "source_urls must be a non-empty list"))
    else:
        has_primary = False
        for idx, src in enumerate(sources):
            if not isinstance(src, dict):
                findings.append(Finding(file_label, snap_id, "BAD_SOURCE_ITEM", "ERROR", f"source_urls[{idx}] must be an object"))
                continue
            url = src.get("url", "")
            stype = src.get("source_type", "")
            if stype not in ALLOWED_SOURCE_TYPES:
                findings.append(Finding(file_label, snap_id, "BAD_SOURCE_TYPE", "ERROR", f"source_urls[{idx}] invalid source_type: {stype}"))
            if stype in PRIMARY_SOURCE_TYPES:
                has_primary = True
                if not _host_allowed(url):
                    findings.append(Finding(file_label, snap_id, "DISALLOWED_PRIMARY_DOMAIN", "ERROR", f"Primary source URL not on allowlist: {url}"))
            elif not isinstance(url, str) or not url.startswith("https://"):
                findings.append(Finding(file_label, snap_id, "NON_HTTPS_SOURCE", "ERROR", f"source_urls[{idx}] must use https://"))
            _parse_iso_date(src.get("retrieved_at"), f"source_urls[{idx}].retrieved_at", findings, file_label, snap_id)
        if not has_primary:
            findings.append(Finding(file_label, snap_id, "NO_PRIMARY_SOURCE", "ERROR", "At least one primary-authority source is required"))

    # Program-specific 2027 guardrails
    citation = str(data.get("authority_citation", ""))
    params = data.get("parameters") if isinstance(data.get("parameters"), dict) else {}

    if program == "MEDICAID_MA" and eff_date and eff_date >= date(2027, 1, 1):
        r_exp = params.get("retroactive_months_expansion")
        r_oth = params.get("retroactive_months_other")
        if r_exp is not None and r_exp != 1:
            findings.append(Finding(file_label, snap_id, "MA_RETRO_EXPANSION_MISMATCH", "ERROR", f"Expected retroactive_months_expansion=1 in 2027, got {r_exp}"))
        if r_oth is not None and r_oth != 2:
            findings.append(Finding(file_label, snap_id, "MA_RETRO_OTHER_MISMATCH", "ERROR", f"Expected retroactive_months_other=2 in 2027, got {r_oth}"))

    if program == "PENNIE" and "155.1025" in citation:
        findings.append(Finding(file_label, snap_id, "UNPINNED_EXTERNAL_REVIEW_CITE", "ERROR", "Do not cite 45 CFR § 155.1025 for external review; use 45 CFR § 147.136 or 40 P.S. § 991.2164e"))

    if program == "MEDICARE" and rule_layer == "MUTABLE_THRESHOLD":
        if not re.search(r"CMS-\d{4}-F\d*|42 CFR", citation):
            findings.append(Finding(file_label, snap_id, "MEDICARE_DOCKET_MISSING", "WARN", "Expected CMS rulemaking docket or 42 CFR reference in authority_citation"))

    # Optional extended appeal_deadlines & escalation_venue checks
    appeal = data.get("appeal_deadlines")
    if isinstance(appeal, dict):
        for field in ("eligibility_appeal", "aid_paid_pending", "internal_plan_appeal", "external_review"):
            rule = appeal.get(field)
            if isinstance(rule, dict):
                basis = rule.get("clock_basis")
                if basis not in ALLOWED_CLOCK_BASES:
                    findings.append(Finding(file_label, snap_id, "BAD_CLOCK_BASIS", "ERROR", f"{field}.clock_basis invalid: {basis}"))
                if basis == "RECEIPT_DATE_PRESUMED_5D":
                    offset = rule.get("presumed_receipt_offset_days")
                    if not isinstance(offset, int) or offset < 1:
                        findings.append(Finding(file_label, snap_id, "BAD_RECEIPT_OFFSET", "ERROR", f"{field} requires integer presumed_receipt_offset_days >= 1"))
                if rule.get("window_unit") not in ALLOWED_WINDOW_UNITS:
                    findings.append(Finding(file_label, snap_id, "BAD_WINDOW_UNIT", "ERROR", f"{field}.window_unit invalid"))

    venue = data.get("escalation_venue")
    if isinstance(venue, dict) and program in ("MEDICAID_MA", "CHIP"):
        if venue.get("excludes_pid_external_review") is not True:
            findings.append(Finding(file_label, snap_id, "PID_EXCLUSION_REQUIRED", "ERROR", f"{program} must set escalation_venue.excludes_pid_external_review=true"))

    return findings


def _iter_json_files(paths: list[str], findings: list[Finding]) -> list[Path]:
    files: list[Path] = []
    for raw in paths:
        p = Path(raw)
        if p.is_symlink():
            findings.append(Finding(str(p), "<symlink>", "SYMLINK_REFUSED", "ERROR", "Refusing symlinked snapshot path"))
            continue
        if p.is_dir():
            for root, dirs, names in os.walk(p, followlinks=False):
                dirs.sort()
                for name in sorted(names):
                    candidate = Path(root) / name
                    if candidate.is_symlink():
                        findings.append(Finding(str(candidate), "<symlink>", "SYMLINK_REFUSED", "ERROR", "Refusing symlinked snapshot file"))
                        continue
                    if candidate.suffix == ".json":
                        files.append(candidate)
        elif p.exists():
            files.append(p)
        else:
            findings.append(Finding(str(p), "<missing>", "FILE_NOT_FOUND", "ERROR", "Snapshot path does not exist"))
    # Deterministic order; dedupe.
    out: list[Path] = []
    seen: set[str] = set()
    for f in files:
        k = str(f)
        if k in seen:
            continue
        seen.add(k)
        out.append(f)
    return out


def _load_schema(schema_path: Path) -> dict[str, Any] | None:
    try:
        if schema_path.is_symlink() or not schema_path.is_file():
            return None
        return json.loads(schema_path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _schema_validate_record(rec: dict[str, Any], schema: dict[str, Any], file_label: str, snap_id: str) -> list[Finding]:
    # Minimal stdlib structural gate tied to canonical schema (required/type/enum/const/pattern/minItems).
    findings: list[Finding] = []
    for k in schema.get("required", []):
        if k not in rec:
            findings.append(Finding(file_label, snap_id, "SCHEMA_REQUIRED", "ERROR", f"schema required missing: {k}"))
    props = schema.get("properties", {})
    for k, spec in props.items():
        if k not in rec:
            continue
        v = rec[k]
        if "const" in spec and v != spec["const"]:
            findings.append(Finding(file_label, snap_id, "SCHEMA_CONST", "ERROR", f"{k} must be {spec['const']!r}"))
        if "enum" in spec and v not in spec["enum"]:
            findings.append(Finding(file_label, snap_id, "SCHEMA_ENUM", "ERROR", f"{k} not in enum: {v!r}"))
        t = spec.get("type")
        if t == "string" and not isinstance(v, str):
            findings.append(Finding(file_label, snap_id, "SCHEMA_TYPE", "ERROR", f"{k} must be string"))
        if t == "object" and not isinstance(v, dict):
            findings.append(Finding(file_label, snap_id, "SCHEMA_TYPE", "ERROR", f"{k} must be object"))
        if t == "array" and not isinstance(v, list):
            findings.append(Finding(file_label, snap_id, "SCHEMA_TYPE", "ERROR", f"{k} must be array"))
        if isinstance(t, list) and "null" in t and v is None:
            pass
        elif isinstance(t, list) and "string" in t and isinstance(v, str):
            pass
        elif isinstance(t, list):
            ok = False
            if "object" in t and isinstance(v, dict): ok = True
            if "array" in t and isinstance(v, list): ok = True
            if "string" in t and isinstance(v, str): ok = True
            if "null" in t and v is None: ok = True
            if not ok and v is not None:
                findings.append(Finding(file_label, snap_id, "SCHEMA_TYPE", "ERROR", f"{k} has wrong type"))
        if isinstance(v, str) and "minLength" in spec and len(v) < spec["minLength"]:
            findings.append(Finding(file_label, snap_id, "SCHEMA_MINLEN", "ERROR", f"{k} too short"))
        if isinstance(v, str) and "pattern" in spec and not re.match(spec["pattern"], v):
            findings.append(Finding(file_label, snap_id, "SCHEMA_PATTERN", "ERROR", f"{k} fails pattern"))
        if isinstance(v, list) and "minItems" in spec and len(v) < spec["minItems"]:
            findings.append(Finding(file_label, snap_id, "SCHEMA_MINITEMS", "ERROR", f"{k} has too few items"))
        if k == "source_urls" and isinstance(v, list):
            item_spec = spec.get("items", {})
            item_req = item_spec.get("required", [])
            item_props = item_spec.get("properties", {})
            for idx, item in enumerate(v):
                if not isinstance(item, dict):
                    findings.append(Finding(file_label, snap_id, "SCHEMA_ITEM_TYPE", "ERROR", f"source_urls[{idx}] must be object"))
                    continue
                for rk in item_req:
                    if rk not in item:
                        findings.append(Finding(file_label, snap_id, "SCHEMA_REQUIRED", "ERROR", f"source_urls[{idx}] missing {rk}"))
                for pk, ps in item_props.items():
                    if pk not in item: continue
                    pv = item[pk]
                    if "enum" in ps and pv not in ps["enum"]:
                        findings.append(Finding(file_label, snap_id, "SCHEMA_ENUM", "ERROR", f"source_urls[{idx}].{pk} invalid"))
                    if ps.get("type") == "string" and not isinstance(pv, str):
                        findings.append(Finding(file_label, snap_id, "SCHEMA_TYPE", "ERROR", f"source_urls[{idx}].{pk} must be string"))
                    if isinstance(pv, str) and "pattern" in ps and not re.match(ps["pattern"], pv):
                        findings.append(Finding(file_label, snap_id, "SCHEMA_PATTERN", "ERROR", f"source_urls[{idx}].{pk} fails pattern"))
    return findings


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Validate PA health snapshot JSON files.")
    parser.add_argument("paths", nargs="+", help="Snapshot JSON files or directories")
    parser.add_argument("--as-of", default=date.today().isoformat(), help="Reference date (YYYY-MM-DD)")
    parser.add_argument("--max-age-days", type=int, default=180, help="Staleness warning threshold")
    parser.add_argument("--fail-on-stale", action="store_true", help="Treat STALE_VERIFICATION warnings as errors")
    parser.add_argument("--fail-on-warn", action="store_true", help="Treat any warning as an error")
    parser.add_argument("--schema", default="", help="Path to canonical pa_health_snapshot.schema.json (optional but recommended)")
    args = parser.parse_args(argv)

    try:
        as_of = date.fromisoformat(args.as_of)
    except ValueError:
        print(json.dumps({"valid": False, "error": f"Invalid --as-of date: {args.as_of}"}, indent=2))
        return 2

    findings: list[Finding] = []
    seen_ids: set[str] = set()

    schema = None
    schema_path = Path(args.schema) if args.schema else (Path(__file__).resolve().parents[1] / "briefings" / "pa-health-public" / "pa_health_snapshot.schema.json")
    if schema_path.exists():
        schema = _load_schema(schema_path)
        if schema is None:
            findings.append(Finding(str(schema_path), "<schema>", "SCHEMA_LOAD_FAILED", "ERROR", "Failed to load canonical schema"))
    elif args.schema:
        findings.append(Finding(str(schema_path), "<schema>", "SCHEMA_NOT_FOUND", "ERROR", "Schema path not found"))

    files = _iter_json_files(args.paths, findings)
    records_all: list[dict[str, Any]] = []
    for path in files:
        label = str(path)
        if path.is_symlink():
            findings.append(Finding(label, "<symlink>", "SYMLINK_REFUSED", "ERROR", "Refusing symlinked snapshot file"))
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            findings.append(Finding(label, "<parse-error>", "JSON_PARSE_ERROR", "ERROR", str(exc)))
            continue
        records = payload if isinstance(payload, list) else [payload]
        for rec in records:
            if not isinstance(rec, dict):
                findings.append(Finding(label, "<non-object>", "NOT_AN_OBJECT", "ERROR", "Snapshot entry must be a JSON object"))
                continue
            if schema is not None:
                findings.extend(_schema_validate_record(rec, schema, label, str(rec.get("snapshot_id", "<missing>"))))
            findings.extend(validate_snapshot(rec, label, as_of, args.max_age_days, seen_ids))
            records_all.append(rec)

    # Cross-record conflict lint: overlapping ACTIVE/HOLD_HARMLESS windows for same key.
    by_key: dict[tuple, list[dict[str, Any]]] = {}
    for rec in records_all:
        key = (rec.get("program"), rec.get("rule_layer"), rec.get("jurisdiction"), rec.get("snapshot_id"))
        # conflict key excludes snapshot_id? we want same semantic slot; use program/rule_layer/jurisdiction/title? better use program+rule_layer+jurisdiction+parameters? Keep conservative: same program/rule_layer/jurisdiction and same snapshot_id prefix family not enough.
        pass
    # Better: same (program, rule_layer, jurisdiction) with overlapping effective/expiration windows and both ACTIVE/HOLD_HARMLESS/FINALIZED.
    active_statuses = {"ACTIVE","HOLD_HARMLESS","FINALIZED"}
    windows: list[tuple[str,str,str,str,str,str]] = []
    for rec in records_all:
        if rec.get("status") not in active_statuses:
            continue
        prog = str(rec.get("program","")); layer=str(rec.get("rule_layer","")); jur=str(rec.get("jurisdiction","")); sid=str(rec.get("snapshot_id",""))
        eff = rec.get("effective_date"); exp = rec.get("expiration_date")
        if isinstance(eff,str) and ISO_DATE_RE.match(eff):
            windows.append((prog,layer,jur,sid,eff,exp if isinstance(exp,str) and ISO_DATE_RE.match(exp) else "9999-12-31"))
    for i in range(len(windows)):
        a=windows[i]
        for j in range(i+1,len(windows)):
            b=windows[j]
            if a[0]!=b[0] or a[1]!=b[1] or a[2]!=b[2] or a[3]==b[3]:
                continue
            # overlap if a.start <= b.end and b.start <= a.end
            if a[4] <= b[5] and b[4] <= a[5]:
                findings.append(Finding("cross-record", a[3], "OVERLAPPING_ACTIVE_WINDOW", "ERROR", f"overlapping active window with {b[3]} for {(a[0],a[1],a[2])}: {a[4]}..{a[5]} overlaps {b[4]}..{b[5]}"))

    if args.fail_on_stale:
        for i, f in enumerate(findings):
            if f.code == "STALE_VERIFICATION":
                findings[i] = Finding(f.file, f.snapshot_id, f.code, "ERROR", f.message)
    if args.fail_on_warn:
        for i, f in enumerate(findings):
            if f.severity == "WARN":
                findings[i] = Finding(f.file, f.snapshot_id, f.code, "ERROR", f.message)
    has_error = any(f.severity == "ERROR" for f in findings)
    output = {
        "valid": not has_error,
        "files_checked": len(files),
        "as_of": as_of.isoformat(),
        "findings": [f.__dict__ for f in findings],
    }
    print(json.dumps(output, indent=2))
    return 1 if has_error else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
