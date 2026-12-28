#!/usr/bin/env python3
"""Zero-dependency validator and drift gate for Keystone compliance matrix."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

CONTROL_ID_RE = re.compile(r"^[A-Z0-9._-]+$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
VERSION_RE = re.compile(r"^\d+\.\d+$")
ALLOWED_SEVERITIES = {"critical", "high", "medium", "low"}
ALLOWED_STATUSES = {"pass", "waived", "open", "n_a"}


def _canonical_controls_digest(controls: list[dict[str, Any]]) -> str:
    # Drift gate tracks regulatory/evidence bindings rather than mutable review_by dates.
    projected = [
        {
            "id": c["id"],
            "authority": c["authority"],
            "severity": c["severity"],
            "status": c["status"],
            "evidence_paths": sorted(c.get("evidence_paths", [])),
            "test_ids": sorted(c.get("test_ids", [])),
            "waiver_id": c.get("waiver_id", ""),
        }
        for c in sorted(controls, key=lambda x: str(x.get("id", "")))
    ]
    payload = json.dumps(projected, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def validate_matrix(
    repo_root: Path,
    matrix_path: Path,
    schema_path: Path | None = None,
    baseline_path: Path | None = None,
    today: dt.date | None = None,
) -> tuple[bool, list[str], str]:
    errors: list[str] = []
    today = today or dt.date.today()

    if not matrix_path.is_file() or matrix_path.is_symlink():
        return False, [f"missing or symlinked matrix: {matrix_path}"], ""

    try:
        data = json.loads(matrix_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return False, [f"invalid matrix JSON: {exc}"], ""

    if not isinstance(data, dict):
        return False, ["matrix root must be an object"], ""

    required_top = {"schema_version", "jurisdiction", "effective_year", "controls"}
    missing_top = sorted(required_top - set(data.keys()))
    if missing_top:
        errors.append(f"missing top-level keys: {missing_top}")

    if schema_path is not None:
        if not schema_path.is_file() or schema_path.is_symlink():
            errors.append(f"missing or symlinked schema: {schema_path}")
        else:
            try:
                schema = json.loads(schema_path.read_text(encoding="utf-8"))
                req_schema = set(schema.get("required", []))
                if not req_schema.issubset(set(data.keys())):
                    errors.append("matrix violates schema required keys")
            except Exception as exc:
                errors.append(f"invalid schema JSON: {exc}")

    version = str(data.get("schema_version", ""))
    if not VERSION_RE.match(version):
        errors.append(f"invalid schema_version: {version!r}")

    jurisdiction = str(data.get("jurisdiction", ""))
    if len(jurisdiction.strip()) < 2:
        errors.append(f"invalid jurisdiction: {jurisdiction!r}")

    eff_year = data.get("effective_year")
    if type(eff_year) is not int or not (2020 <= eff_year <= 2100):
        errors.append(f"invalid effective_year: {eff_year!r}")

    controls = data.get("controls")
    if not isinstance(controls, list) or not controls:
        errors.append("controls must be a non-empty list")
        return False, errors, ""

    seen_ids: set[str] = set()
    req_ctrl = {"id", "authority", "severity", "status", "evidence_paths", "test_ids", "review_by"}
    for idx, ctrl in enumerate(controls):
        if not isinstance(ctrl, dict):
            errors.append(f"controls[{idx}] must be an object")
            continue
        missing = sorted(req_ctrl - set(ctrl.keys()))
        if missing:
            errors.append(f"controls[{idx}] missing keys: {missing}")
            continue

        cid = str(ctrl["id"])
        if not CONTROL_ID_RE.match(cid):
            errors.append(f"controls[{idx}] invalid id: {cid!r}")
        if cid in seen_ids:
            errors.append(f"duplicate control id: {cid}")
        seen_ids.add(cid)

        sev = str(ctrl["severity"])
        if sev not in ALLOWED_SEVERITIES:
            errors.append(f"{cid}: invalid severity {sev!r}")

        status = str(ctrl["status"])
        if status not in ALLOWED_STATUSES:
            errors.append(f"{cid}: invalid status {status!r}")

        review_str = str(ctrl["review_by"])
        if not DATE_RE.match(review_str):
            errors.append(f"{cid}: invalid review_by date {review_str!r}")
        else:
            try:
                review_date = dt.date.fromisoformat(review_str)
                if sev in {"critical", "high"} and status in {"pass", "waived"} and review_date < today:
                    errors.append(f"{cid}: expired review_by {review_str} for {sev}/{status}")
            except ValueError:
                errors.append(f"{cid}: unparseable review_by {review_str!r}")

        ev_paths = ctrl["evidence_paths"]
        if not isinstance(ev_paths, list):
            errors.append(f"{cid}: evidence_paths must be a list")
            ev_paths = []

        if status == "pass":
            if not ev_paths:
                errors.append(f"{cid}: pass requires at least one evidence_path")
            for rel in ev_paths:
                target = repo_root / str(rel)
                if target.is_symlink() or not target.is_file():
                    errors.append(f"{cid}: missing evidence file {rel}")

        if status == "waived" and not str(ctrl.get("waiver_id", "")).strip():
            errors.append(f"{cid}: waived status requires waiver_id")

        if sev in {"critical", "high"} and status == "open":
            errors.append(f"{cid}: blocking {sev} control is open")

        test_ids = ctrl["test_ids"]
        if not isinstance(test_ids, list) or not all(isinstance(x, str) for x in test_ids):
            errors.append(f"{cid}: test_ids must be a list of strings")

    digest = _canonical_controls_digest(controls)

    if baseline_path is not None:
        if not baseline_path.is_file() or baseline_path.is_symlink():
            errors.append(f"missing or symlinked baseline: {baseline_path}")
        else:
            try:
                baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
                expected = str(baseline.get("controls_sha256", "")).strip()
                if expected and expected != digest:
                    errors.append(f"compliance drift detected: expected={expected} actual={digest}")
            except Exception as exc:
                errors.append(f"invalid baseline JSON: {exc}")

    return len(errors) == 0, errors, digest


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate compliance matrix and check CI drift.")
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--matrix", default="docs/compliance_matrix.json")
    parser.add_argument("--schema", default="docs/compliance_matrix.schema.json")
    parser.add_argument("--baseline", default="config/compliance_matrix.baseline.json")
    parser.add_argument("--references", default="Health/resources/REFERENCES.csv")
    parser.add_argument("--carc-map", default="Health/resources/carc_reference_map.json")
    parser.add_argument("--write-baseline", action="store_true")
    args = parser.parse_args()

    repo_root = Path(args.repo_root).resolve()
    matrix_path = repo_root / args.matrix
    schema_path = repo_root / args.schema if args.schema else None
    baseline_path = repo_root / args.baseline if args.baseline else None

    ok, errors, digest = validate_matrix(
        repo_root=repo_root,
        matrix_path=matrix_path,
        schema_path=schema_path,
        baseline_path=None if args.write_baseline else baseline_path,
    )
    refs_path = repo_root / args.references
    refs_sha = ""
    if refs_path.exists() and refs_path.is_file() and not refs_path.is_symlink():
        refs_sha = _sha256_file(refs_path)
    elif args.references:
        errors.append(f"missing or symlinked references: {refs_path}")
        ok = False

    carc_path = repo_root / args.carc_map
    carc_sha = ""
    if carc_path.exists() and carc_path.is_file() and not carc_path.is_symlink():
        carc_sha = _sha256_file(carc_path)
    elif args.carc_map:
        errors.append(f"missing or symlinked carc map: {carc_path}")
        ok = False

    if args.write_baseline and baseline_path is not None:
        baseline_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"matrix": args.matrix, "controls_sha256": digest, "references_sha256": refs_sha, "carc_map_sha256": carc_sha}
        baseline_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(json.dumps({"ok": ok, "baseline": args.baseline, "controls_sha256": digest, "references_sha256": refs_sha, "carc_map_sha256": carc_sha, "errors": errors}, ensure_ascii=False))
        return 0 if ok else 1

    # verify references hash against baseline when present
    if baseline_path is not None and baseline_path.is_file():
        try:
            baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
            expected_refs = str(baseline.get("references_sha256", "")).strip()
            if expected_refs and refs_sha and expected_refs != refs_sha:
                errors.append(f"references drift detected: expected={expected_refs} actual={refs_sha}")
                ok = False
            expected_carc = str(baseline.get("carc_map_sha256", "")).strip()
            if expected_carc and carc_sha and expected_carc != carc_sha:
                errors.append(f"carc map drift detected: expected={expected_carc} actual={carc_sha}")
                ok = False
        except Exception as exc:
            errors.append(f"invalid baseline JSON while checking references: {exc}")
            ok = False

    print(json.dumps({"ok": ok, "controls_sha256": digest, "references_sha256": refs_sha, "carc_map_sha256": carc_sha, "errors": errors}, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
