#!/usr/bin/env python3
"""Deterministic stdlib verifier for MPFS, GPCI, and NCCI PTP pack diffs.

Purpose:
  Compare two MPFS/GPCI/NCCI PTP JSONL pack directories and emit a deterministic
  diff report with fail-closed integrity and policy gates.

Inputs (per pack dir):
  - pack.manifest.json  (files -> sha256 hex digest; both-directions verified)
  - mpfs.jsonl          (MPFS rows)
  - gpci.jsonl          (GPCI rows)
  - ncci_ptp.jsonl      (NCCI PTP rows)

Safety/integrity:
  - stdlib-only; no network calls
  - refuses symlinks/unsafe manifest paths; duplicate JSON keys/BOM rejected
  - Decimal-only numeric parsing (rejects float/bool/NaN/Infinity)
  - atomic report write (temp+fsync+replace), symlinked output refused
  - report_sha256 hashes normalized payload (excludes ephemeral old/new paths)

Exit codes:
  0 = pass (no gate violations)
  1 = gate violations (report written)
  2 = integrity/input/usage error (fail closed; no trusted report)

Real-world use case:
  Compare last quarter's MPFS/GPCI/NCCI pack to a candidate update before release.
  Example:
    python3 scripts/verify_mpfs_gpci_ncci_pack_diff.py \
      --old Health/fixtures/packs_mpfs/prev \
      --new Health/fixtures/packs_mpfs/current \
      --out /tmp/pack_diff_report.json
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from typing import Any

HCPCS_RE = re.compile(r"^[A-Z0-9]{5}$")
REQUIRED_FILES = ("mpfs.jsonl", "gpci.jsonl", "ncci_ptp.jsonl")
DEFAULT_MAX_RVU_DRIFT_PCT = Decimal("25")
DEFAULT_MAX_CF_DRIFT_PCT = Decimal("10")
DEFAULT_MAX_GPCI_DRIFT_PCT = Decimal("15")
GPCI_MIN = Decimal("0.50")
GPCI_MAX = Decimal("2.50")


class PackDiffError(ValueError):
    """Raised when a pack fails integrity, schema, or gate validation."""


@dataclass(frozen=True)
class GateConfig:
    max_rvu_drift_pct: Decimal = DEFAULT_MAX_RVU_DRIFT_PCT
    max_cf_drift_pct: Decimal = DEFAULT_MAX_CF_DRIFT_PCT
    max_gpci_drift_pct: Decimal = DEFAULT_MAX_GPCI_DRIFT_PCT
    allow_ncci_deletions: bool = False
    allow_ncci_zero_additions: bool = False
    allow_ncci_downgrades: bool = False


# --- Parsing / normalization (fail-closed) ---

def parse_decimal(value: Any, field: str, *, allow_none: bool = False) -> Decimal | None:
    if value is None and allow_none:
        return None
    if isinstance(value, (bool, float)):
        raise PackDiffError(f"Invalid numeric type for {field}: {type(value).__name__}")
    if value is None or isinstance(value, (dict, list)):
        raise PackDiffError(f"Unparseable Decimal for {field}: {value!r}")
    text = str(value).strip()
    if not text:
        raise PackDiffError(f"Empty Decimal for {field}")
    try:
        dec = Decimal(text)
    except InvalidOperation as exc:
        raise PackDiffError(f"Unparseable Decimal for {field}: {value!r}") from exc
    if not dec.is_finite():
        raise PackDiffError(f"Non-finite Decimal for {field}: {value!r}")
    return dec


def normalize_hcpcs(value: Any, field: str) -> str:
    if not isinstance(value, str):
        raise PackDiffError(f"Expected string for {field}")
    code = value.strip().upper()
    if not HCPCS_RE.match(code):
        raise PackDiffError(f"Invalid HCPCS/CPT code for {field}: {value!r}")
    return code


# --- Canonical hashing / atomic IO ---

def canonical_json_bytes(payload: Any) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def sha256_file(path: Path) -> str:
    if path.is_symlink() or not path.is_file():
        raise PackDiffError(f"Refusing non-regular or symlinked file: {path}")
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _fsync_dir(path: Path) -> None:
    # Best-effort directory fsync for durability across crashes.
    flags = getattr(os, "O_RDONLY", 0)
    o_directory = getattr(os, "O_DIRECTORY", 0)
    try:
        fd = os.open(str(path), flags | o_directory)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


def atomic_write_bytes(target: Path, data: bytes, mode: int = 0o600) -> None:
    parent = target.parent
    if parent.is_symlink():
        raise PackDiffError(f"Refusing symlinked output directory: {parent}")
    if target.exists() and target.is_symlink():
        raise PackDiffError(f"Refusing symlinked output file: {target}")
    if target.exists() and target.is_dir():
        raise PackDiffError(f"Refusing directory as output file: {target}")
    parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=str(parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
            os.fchmod(fh.fileno(), mode)
        os.replace(tmp_path, target)
        _fsync_dir(parent)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


# --- Manifest integrity (both directions, symlink-safe) ---

def _reject_unsafe_relpath(rel_name: str) -> None:
    if not isinstance(rel_name, str) or not rel_name:
        raise PackDiffError("Invalid manifest path")
    if rel_name.startswith("/") or "\\" in rel_name:
        raise PackDiffError(f"Unsafe manifest path: {rel_name!r}")
    parts = Path(rel_name).parts
    if any(part in ("", ".", "..") for part in parts):
        raise PackDiffError(f"Unsafe manifest path: {rel_name!r}")


def _load_json_object_no_dupes(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    if text.startswith("\ufeff"):
        raise PackDiffError(f"UTF-8 BOM not allowed: {path}")
    obj = _json_object_no_dupes(text, where=str(path))
    return obj


def verify_pack_manifest(pack_dir: Path) -> dict[str, str]:
    if pack_dir.is_symlink() or not pack_dir.is_dir():
        raise PackDiffError(f"Invalid pack directory: {pack_dir}")
    manifest_path = pack_dir / "pack.manifest.json"
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise PackDiffError(f"Missing or symlinked pack.manifest.json in {pack_dir}")
    raw = _load_json_object_no_dupes(manifest_path)
    if not isinstance(raw, dict) or not isinstance(raw.get("files"), dict):
        raise PackDiffError(f"Malformed pack.manifest.json in {pack_dir}")
    files_map: dict[str, str] = {}
    for rel_name, expected in raw["files"].items():
        _reject_unsafe_relpath(rel_name)
        if not isinstance(expected, str):
            raise PackDiffError(f"Invalid manifest entry in {pack_dir}")
        candidate = pack_dir / rel_name
        actual = sha256_file(candidate)
        if not hmac.compare_digest(actual.lower(), expected.strip().lower()):
            raise PackDiffError(f"SHA-256 mismatch for {pack_dir / rel_name}")
        files_map[rel_name] = actual
    for req in REQUIRED_FILES:
        if req not in files_map:
            raise PackDiffError(f"Missing required table {req} in {pack_dir}/pack.manifest.json")
    # Both directions: no unlisted files in pack dir (except manifest itself).
    actual_files = set()
    for p in pack_dir.iterdir():
        if p.name == "pack.manifest.json":
            continue
        if p.is_symlink() or not p.is_file():
            raise PackDiffError(f"Unexpected non-regular/symlinked entry in pack: {p.name}")
        actual_files.add(p.name)
    declared = set(files_map.keys())
    unlisted = sorted(actual_files - declared)
    missing = sorted(declared - actual_files)
    if unlisted:
        raise PackDiffError(f"Unlisted files in pack: {unlisted}")
    if missing:
        raise PackDiffError(f"Declared files missing from pack: {missing}")
    return dict(sorted(files_map.items()))


def _json_object_no_dupes(s: str, *, where: str) -> dict[str, Any]:
    def _hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for k, v in pairs:
            if k in out:
                raise PackDiffError(f"Duplicate JSON key {k!r} at {where}")
            out[k] = v
        return out
    obj = json.loads(s, object_pairs_hook=_hook)
    if not isinstance(obj, dict):
        raise PackDiffError(f"Expected object at {where}")
    return obj


# --- JSONL loading (BOM/duplicate-key/line-number errors) ---

def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for line_no, line in enumerate(fh, start=1):
            if line_no == 1 and line.startswith("\ufeff"):
                raise PackDiffError(f"UTF-8 BOM not allowed: {path}")
            stripped = line.strip()
            if not stripped:
                continue
            where = f"{path}:{line_no}"
            try:
                obj = _json_object_no_dupes(stripped, where=where)
            except json.JSONDecodeError as exc:
                raise PackDiffError(f"Invalid JSON at {where}") from exc
            rows.append(obj)
    return rows


def pct_change(old: Decimal, new: Decimal) -> str | None:
    if old == Decimal("0"):
        return None
    pct = ((new - old) / abs(old)) * Decimal("100")
    return str(pct.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


# --- Domain indexing (natural keys, strict schema/Decimal bounds) ---

def index_mpfs(rows: list[dict[str, Any]]) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for row in rows:
        code = normalize_hcpcs(row.get("hcpcs_code"), "hcpcs_code")
        mod = str(row.get("modifier", "")).strip().upper()
        loc = str(row.get("locality_or_ra", "")).strip().upper()
        if not loc:
            raise PackDiffError(f"Missing locality_or_ra for MPFS {code}")
        key = f"{code}|{mod}|{loc}"
        if key in out:
            raise PackDiffError(f"Duplicate MPFS key: {key}")
        work_rvu = parse_decimal(row.get("work_rvu"), "work_rvu")
        pe_nonfac = parse_decimal(row.get("pe_rvu_nonfac"), "pe_rvu_nonfac")
        pe_fac = parse_decimal(row.get("pe_rvu_fac"), "pe_rvu_fac")
        mp_rvu = parse_decimal(row.get("mp_rvu"), "mp_rvu")
        cf = parse_decimal(row.get("conversion_factor"), "conversion_factor")
        status = str(row.get("status_indicator", "")).strip().upper()
        assert work_rvu is not None and pe_nonfac is not None and pe_fac is not None
        assert mp_rvu is not None and cf is not None
        if min(work_rvu, pe_nonfac, pe_fac, mp_rvu) < Decimal("0") or cf <= Decimal("0"):
            raise PackDiffError(f"Out-of-range MPFS values for {key}")
        out[key] = {
            "work_rvu": str(work_rvu),
            "pe_rvu_nonfac": str(pe_nonfac),
            "pe_rvu_fac": str(pe_fac),
            "mp_rvu": str(mp_rvu),
            "conversion_factor": str(cf),
            "status_indicator": status,
        }
    return out


def index_gpci(rows: list[dict[str, Any]]) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for row in rows:
        area = str(row.get("rating_area_or_locality", "")).strip().upper()
        year = str(row.get("effective_year", "")).strip()
        if not area or not year:
            raise PackDiffError("Missing rating_area_or_locality or effective_year in GPCI")
        key = f"{area}|{year}"
        if key in out:
            raise PackDiffError(f"Duplicate GPCI key: {key}")
        work_g = parse_decimal(row.get("work_gpci"), "work_gpci")
        pe_g = parse_decimal(row.get("pe_gpci"), "pe_gpci")
        mp_g = parse_decimal(row.get("mp_gpci"), "mp_gpci")
        assert work_g is not None and pe_g is not None and mp_g is not None
        for label, val in (("work_gpci", work_g), ("pe_gpci", pe_g), ("mp_gpci", mp_g)):
            if val < GPCI_MIN or val > GPCI_MAX:
                raise PackDiffError(f"GPCI out of bounds for {key} ({label}={val})")
        out[key] = {
            "work_gpci": str(work_g),
            "pe_gpci": str(pe_g),
            "mp_gpci": str(mp_g),
        }
    return out


def index_ncci(rows: list[dict[str, Any]]) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for row in rows:
        col1 = normalize_hcpcs(row.get("col1_hcpcs"), "col1_hcpcs")
        col2 = normalize_hcpcs(row.get("col2_hcpcs"), "col2_hcpcs")
        start = str(row.get("effective_start", "")).strip()
        if not start:
            raise PackDiffError(f"Missing effective_start for NCCI {col1}/{col2}")
        indicator = str(row.get("modifier_indicator", "")).strip()
        if indicator not in {"0", "1", "9"}:
            raise PackDiffError(f"Invalid modifier_indicator for {col1}/{col2}: {indicator!r}")
        deletion_date = row.get("deletion_date")
        if deletion_date is not None and not isinstance(deletion_date, str):
            raise PackDiffError(f"Invalid deletion_date for {col1}/{col2}")
        key = f"{col1}|{col2}|{start}"
        if key in out:
            raise PackDiffError(f"Duplicate NCCI key: {key}")
        out[key] = {
            "modifier_indicator": indicator,
            "deletion_date": "" if deletion_date is None else deletion_date.strip(),
        }
    return out


# --- Deterministic diff + gate evaluation ---

def diff_tables(
    old_map: dict[str, dict[str, str]],
    new_map: dict[str, dict[str, str]],
    numeric_fields: tuple[str, ...],
) -> dict[str, Any]:
    old_keys = sorted(old_map.keys())
    new_keys = sorted(new_map.keys())
    added = [{"key": k, "new": new_map[k]} for k in new_keys if k not in old_map]
    removed = [{"key": k, "old": old_map[k]} for k in old_keys if k not in new_map]
    changed: list[dict[str, Any]] = []
    unchanged = 0
    for key in old_keys:
        if key not in new_map:
            continue
        old_row = old_map[key]
        new_row = new_map[key]
        if old_row == new_row:
            unchanged += 1
            continue
        deltas: dict[str, dict[str, str | None]] = {}
        for field in numeric_fields:
            o_val = Decimal(old_row[field])
            n_val = Decimal(new_row[field])
            if o_val != n_val:
                deltas[field] = {
                    "old": str(o_val),
                    "new": str(n_val),
                    "delta": str(n_val - o_val),
                    "pct_delta": pct_change(o_val, n_val),
                }
        changed.append(
            {
                "key": key,
                "old": old_row,
                "new": new_row,
                "deltas": deltas,
            }
        )
    return {
        "counts": {
            "added": len(added),
            "removed": len(removed),
            "changed": len(changed),
            "unchanged": unchanged,
        },
        "added": added,
        "removed": removed,
        "changed": changed,
    }


def load_allowlist(path: Path | None) -> set[str]:
    if path is None:
        return set()
    if path.is_symlink() or not path.is_file():
        raise PackDiffError(f"Refusing non-regular or symlinked allowlist: {path}")
    data = _load_json_object_no_dupes(path)
    if not isinstance(data.get("allowed_violations"), list):
        raise PackDiffError("Malformed allowlist JSON: expected allowed_violations list")
    return {str(item).strip() for item in data["allowed_violations"]}


def evaluate_gates(
    diffs: dict[str, Any],
    gate: GateConfig,
    allowlist: set[str],
) -> list[dict[str, str]]:
    violations: list[dict[str, str]] = []

    def record(code: str, target: str, message: str) -> None:
        token = f"{code}:{target}"
        if token not in allowlist:
            violations.append({"code": code, "target": target, "message": message})

    mpfs = diffs["mpfs"]
    for item in mpfs["removed"]:
        record("MPFS_REMOVED", item["key"], "MPFS record removed")
    for item in mpfs["changed"]:
        key = item["key"]
        for field, info in item["deltas"].items():
            pct_str = info["pct_delta"]
            if pct_str is None:
                continue
            pct = abs(Decimal(pct_str))
            limit = gate.max_cf_drift_pct if field == "conversion_factor" else gate.max_rvu_drift_pct
            if pct > limit:
                record(
                    "MPFS_DRIFT_EXCEEDED",
                    f"{key}.{field}",
                    f"{field} drift {pct}% exceeds {limit}%",
                )

    gpci = diffs["gpci"]
    for item in gpci["removed"]:
        record("GPCI_REMOVED", item["key"], "GPCI rating area/locality removed")
    for item in gpci["changed"]:
        key = item["key"]
        for field, info in item["deltas"].items():
            pct_str = info["pct_delta"]
            if pct_str is None:
                continue
            pct = abs(Decimal(pct_str))
            if pct > gate.max_gpci_drift_pct:
                record(
                    "GPCI_DRIFT_EXCEEDED",
                    f"{key}.{field}",
                    f"{field} drift {pct}% exceeds {gate.max_gpci_drift_pct}%",
                )

    ncci = diffs["ncci_ptp"]
    if not gate.allow_ncci_deletions:
        for item in ncci["removed"]:
            record("NCCI_REMOVED", item["key"], "NCCI PTP edit removed (potential unbundling)")
    if not gate.allow_ncci_zero_additions:
        for item in ncci["added"]:
            if item["new"].get("modifier_indicator") == "0":
                record("NCCI_ZERO_ADDED", item["key"], "New non-modifiable (0) NCCI PTP edit")
    if not gate.allow_ncci_downgrades:
        for item in ncci["changed"]:
            old_ind = item["old"].get("modifier_indicator")
            new_ind = item["new"].get("modifier_indicator")
            if old_ind == "0" and new_ind in {"1", "9"}:
                record("NCCI_DOWNGRADE", item["key"], f"Indicator weakened {old_ind}->{new_ind}")
            elif old_ind == "1" and new_ind == "9":
                record("NCCI_DOWNGRADE", item["key"], f"Indicator weakened {old_ind}->{new_ind}")

    return violations


# --- Orchestration / report contract ---

def run_verifier(
    old_dir: Path,
    new_dir: Path,
    out_path: Path,
    gate: GateConfig,
    allowlist_path: Path | None = None,
) -> dict[str, Any]:
    old_hashes = verify_pack_manifest(old_dir)
    new_hashes = verify_pack_manifest(new_dir)
    allowlist = load_allowlist(allowlist_path)

    old_mpfs = index_mpfs(load_jsonl(old_dir / "mpfs.jsonl"))
    new_mpfs = index_mpfs(load_jsonl(new_dir / "mpfs.jsonl"))
    old_gpci = index_gpci(load_jsonl(old_dir / "gpci.jsonl"))
    new_gpci = index_gpci(load_jsonl(new_dir / "gpci.jsonl"))
    old_ncci = index_ncci(load_jsonl(old_dir / "ncci_ptp.jsonl"))
    new_ncci = index_ncci(load_jsonl(new_dir / "ncci_ptp.jsonl"))

    diffs = {
        "mpfs": diff_tables(
            old_mpfs,
            new_mpfs,
            ("work_rvu", "pe_rvu_nonfac", "pe_rvu_fac", "mp_rvu", "conversion_factor"),
        ),
        "gpci": diff_tables(old_gpci, new_gpci, ("work_gpci", "pe_gpci", "mp_gpci")),
        "ncci_ptp": diff_tables(old_ncci, new_ncci, ()),
    }
    violations = evaluate_gates(diffs, gate, allowlist)

    report_body = {
        "old_pack": {"path": str(old_dir), "files_sha256": old_hashes},
        "new_pack": {"path": str(new_dir), "files_sha256": new_hashes},
        "diffs": diffs,
        "violations": violations,
        "passed": len(violations) == 0,
    }
    hash_payload = {
        "old_pack": {"files_sha256": old_hashes},
        "new_pack": {"files_sha256": new_hashes},
        "diffs": diffs,
        "violations": violations,
        "passed": len(violations) == 0,
    }
    report_sha256 = hashlib.sha256(canonical_json_bytes(hash_payload)).hexdigest()
    report = {**report_body, "report_sha256": report_sha256}

    encoded = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode("utf-8")
    atomic_write_bytes(out_path, encoded, mode=0o600)
    return report


# --- CLI ---

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Verify MPFS, GPCI, and NCCI PTP pack diffs.")
    parser.add_argument("--old", required=True, type=Path, help="Previous pack directory")
    parser.add_argument("--new", required=True, type=Path, help="Candidate pack directory")
    parser.add_argument("--out", required=True, type=Path, help="Output diff_report.json path")
    parser.add_argument("--allowlist", type=Path, help="Optional JSON violation allowlist")
    parser.add_argument("--max-rvu-drift-pct", type=str, default=str(DEFAULT_MAX_RVU_DRIFT_PCT))
    parser.add_argument("--max-cf-drift-pct", type=str, default=str(DEFAULT_MAX_CF_DRIFT_PCT))
    parser.add_argument("--max-gpci-drift-pct", type=str, default=str(DEFAULT_MAX_GPCI_DRIFT_PCT))
    parser.add_argument("--allow-ncci-deletions", action="store_true")
    parser.add_argument("--allow-ncci-zero-additions", action="store_true")
    parser.add_argument("--allow-ncci-downgrades", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        gate = GateConfig(
            max_rvu_drift_pct=parse_decimal(args.max_rvu_drift_pct, "max_rvu_drift_pct") or DEFAULT_MAX_RVU_DRIFT_PCT,
            max_cf_drift_pct=parse_decimal(args.max_cf_drift_pct, "max_cf_drift_pct") or DEFAULT_MAX_CF_DRIFT_PCT,
            max_gpci_drift_pct=parse_decimal(args.max_gpci_drift_pct, "max_gpci_drift_pct") or DEFAULT_MAX_GPCI_DRIFT_PCT,
            allow_ncci_deletions=args.allow_ncci_deletions,
            allow_ncci_zero_additions=args.allow_ncci_zero_additions,
            allow_ncci_downgrades=args.allow_ncci_downgrades,
        )
        report = run_verifier(args.old, args.new, args.out, gate, args.allowlist)
    except PackDiffError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 2

    if not report["passed"]:
        print(f"FAIL: {len(report['violations'])} gate violation(s); report={args.out}", file=sys.stderr)
        return 1

    print(f"OK: report={args.out} sha256={report['report_sha256']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
