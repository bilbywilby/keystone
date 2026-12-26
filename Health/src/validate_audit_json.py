#!/usr/bin/env python3
# ==============================================================================
# Health/src/validate_audit_json.py
# Real-world audit JSON structural validator (stdlib-only)
# ------------------------------------------------------------------------------
# Purpose:
#   Quick operator-facing validation for Keystone Health audit JSON files.
#   Checks JSON parseability, required top-level shape, integer-cent money
#   fields, and basic chronology/finding structure. Emits JSON receipt to stdout
#   and human summary to stderr.
#
# Usage:
#   python3 Health/src/validate_audit_json.py Health/fixtures/claim_fixtures.json
#   python3 Health/src/validate_audit_json.py --json file1.json file2.json
#
# Exit codes:
#   0 = all files valid
#   1 = validation errors or usage error
# ==============================================================================

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED_ROOT = {"schema_version", "metadata", "claim_summary", "chronology", "findings"}
NON_NEG_CENT_FIELDS = {"billed_cents", "allowed_cents", "paid_cents", "qpa_or_fmv_cents", "patient_resp_cents"}
SIGNED_CENT_FIELDS = {"disputed_delta_cents"}


def _err(code: str, path: str, message: str) -> dict[str, str]:
    return {"code": code, "path": path, "message": message}


def _is_strict_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def validate_payload(payload: Any) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []
    if not isinstance(payload, dict):
        return [_err("ROOT_TYPE_INVALID", "", "payload must be a JSON object")]

    # Detect shape: audit-output payload vs raw claim record.
    is_audit_output = "schema_version" in payload or "claim_summary" in payload or "findings" in payload
    if is_audit_output:
        for key in sorted(REQUIRED_ROOT - set(payload.keys())):
            errors.append(_err("MISSING_REQUIRED_FIELD", key, "required field missing"))
        if not isinstance(payload.get("metadata"), dict):
            errors.append(_err("TYPE_INVALID", "metadata", "metadata must be an object"))
        if not isinstance(payload.get("claim_summary"), dict):
            errors.append(_err("TYPE_INVALID", "claim_summary", "claim_summary must be an object"))
        if not isinstance(payload.get("chronology"), list):
            errors.append(_err("TYPE_INVALID", "chronology", "chronology must be an array"))
        if not isinstance(payload.get("findings"), list):
            errors.append(_err("TYPE_INVALID", "findings", "findings must be an array"))

        summary = payload.get("claim_summary")
        if isinstance(summary, dict):
            for field in sorted(NON_NEG_CENT_FIELDS | SIGNED_CENT_FIELDS):
                if field not in summary:
                    continue
                value = summary[field]
                if not _is_strict_int(value):
                    errors.append(_err("CENT_TYPE_INVALID", f"claim_summary.{field}", f"must be int cents, got {type(value).__name__}"))
                elif field in NON_NEG_CENT_FIELDS and value < 0:
                    errors.append(_err("CENT_RANGE_INVALID", f"claim_summary.{field}", "must be >= 0"))

        findings = payload.get("findings")
        if isinstance(findings, list):
            for i, finding in enumerate(findings):
                p = f"findings[{i}]"
                if not isinstance(finding, dict):
                    errors.append(_err("TYPE_INVALID", p, "finding must be object"))
                    continue
                for field in ("finding_id", "severity", "rule_code", "summary"):
                    if not isinstance(finding.get(field), str) or not finding.get(field):
                        errors.append(_err("FIELD_INVALID", f"{p}.{field}", "required non-empty string"))
                for field in ("observed_cents", "threshold_cents", "variance_cents"):
                    if field in finding and not _is_strict_int(finding[field]):
                        errors.append(_err("CENT_TYPE_INVALID", f"{p}.{field}", f"must be int cents, got {type(finding[field]).__name__}"))
        return errors

    # Not an audit-output payload.
    errors.append(_err("SHAPE_UNSUPPORTED", "", "This is not an audit-result file (expected schema_version/claim_summary/findings). It may be a raw claim file; use plain_english_summary.py or the audit engine/CLI."))
    return errors


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for k, v in pairs:
        if k in obj:
            raise ValueError(f"duplicate JSON key: {k}")
        obj[k] = v
    return obj


def _load_payloads(path: Path) -> list[tuple[str, Any]]:
    raw = path.read_text(encoding="utf-8")
    if raw.startswith("\ufeff"):
        raise ValueError("UTF-8 BOM not allowed")
    data = json.loads(raw, object_pairs_hook=_reject_duplicate_keys)
    if isinstance(data, list):
        return [(f"{path}[{i}]", item) for i, item in enumerate(data)]
    return [(str(path), data)]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="validate_audit_json.py")
    ap.add_argument("files", nargs="+", help="Audit JSON file(s) to validate")
    ap.add_argument("--json", action="store_true", dest="emit_json", help="Emit JSON receipt to stdout")
    args = ap.parse_args(argv)

    results = []
    total_errors = 0
    for name in args.files:
        path = Path(name)
        try:
            payloads = _load_payloads(path)
        except Exception as exc:
            errs = [_err("PARSE_ERROR", str(path), str(exc))]
            results.append({"file": str(path), "ok": False, "errors": errs})
            total_errors += len(errs)
            continue
        file_errors: list[dict[str, str]] = []
        for label, payload in payloads:
            for e in validate_payload(payload):
                e2 = dict(e)
                e2["path"] = f"{label}:{e2['path']}" if e2["path"] else label
                file_errors.append(e2)
        results.append({"file": str(path), "ok": not file_errors, "error_count": len(file_errors), "errors": file_errors})
        total_errors += len(file_errors)

    receipt = {"ok": total_errors == 0, "files": len(results), "error_count": total_errors, "results": results}
    if args.emit_json:
        sys.stdout.write(json.dumps(receipt, ensure_ascii=False) + "\n")
    else:
        for r in results:
            status = "OK" if r["ok"] else f"FAIL ({r['error_count']})"
            sys.stderr.write(f"{status} {r['file']}\n")
            for e in r["errors"][:20]:
                sys.stderr.write(f"  - [{e['code']}] {e['path']}: {e['message']}\n")
        sys.stderr.write(f"Summary: {'OK' if receipt['ok'] else 'FAIL'} files={receipt['files']} errors={receipt['error_count']}\n")
    return 0 if receipt["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
