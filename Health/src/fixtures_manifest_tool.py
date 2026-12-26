#!/usr/bin/env python3
# ==============================================================================
# Health/src/fixtures_manifest_tool.py
# Zero-dependency stdlib CLI: populate/verify Health/fixtures/fixtures_manifest.json
# ------------------------------------------------------------------------------
# Purpose:
#   Populates and validates the companion fixture manifest
#   (Health/fixtures/fixtures_manifest.json). Keeps JSON fixtures comment-free
#   while documenting scenarios/invariants and enforcing byte-level integrity.
#
# Subcommands:
#   populate  - recompute sha256_raw_utf8 and byte_length for each manifest entry
#               (atomic write: mkstemp + fsync + os.replace). Optional
#               --update-canonical recomputes sha256_canonical_jcs (RFC 8785-like
#               deterministic JSON serialization).
#   verify    - enforce manifest validation rules; emits grouped errors to stderr
#               (uses validation_summary.format_validation_summary when available,
#               fallback formatter otherwise). Optional --json emits a machine
#               receipt to stdout.
#
# Validation rules enforced:
#   - Safe fixture paths only (no abs paths, no "..", no slashes/backslashes)
#   - Symlink refusal (lstat + O_NOFOLLOW where available) and regular-file only
#   - No UTF-8 BOM; no duplicate JSON keys; strict UTF-8 JSON parsing
#   - Manifest entry completeness vs on-disk claim_fixtures*.json files (no orphans)
#   - sha256_raw_utf8 (lowercase hex) and byte_length match actual raw bytes
#     (constant-time digest compare via hmac.compare_digest)
#   - Optional sha256_canonical_jcs verification
#   - record_count matches parsed fixture container length (list or {"records": []})
#   - Required metadata fields present (summary, expected_invariants, etc.)
#
# Run:
#   python3 Health/src/fixtures_manifest_tool.py populate
#   python3 Health/src/fixtures_manifest_tool.py verify --json
#   # with stderr summary formatter resolution:
#   PYTHONPATH="Health:Health/src" python3 Health/src/fixtures_manifest_tool.py verify --json
# ==============================================================================
"""Manage and validate Health/fixtures/fixtures_manifest.json (stdlib only)."""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import re
import stat
import sys
import tempfile
from pathlib import Path
from typing import Any

MANIFEST_NAME = "fixtures_manifest.json"
FILE_RE = re.compile(r"^claim_fixtures[a-z0-9_]*\.json$")
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
SEMVER_RE = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")
UTF8_BOM = b"\xef\xbb\xbf"


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"Duplicate JSON key: {key}")
        obj[key] = value
    return obj


def _read_regular_bytes(path: Path) -> bytes:
    st_l = os.lstat(path)
    if stat.S_ISLNK(st_l.st_mode):
        raise ValueError(f"Refusing symlink: {path}")
    flags = os.O_RDONLY
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(path, flags)
    try:
        st_f = os.fstat(fd)
        if not stat.S_ISREG(st_f.st_mode):
            raise ValueError(f"Not a regular file: {path}")
        out = bytearray()
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            out.extend(chunk)
        return bytes(out)
    finally:
        os.close(fd)


def _safe_read_child_fixture(fixtures_dir: Path, rel_name: str, errors: list[str], path_label: str) -> tuple[Path | None, bytes | None]:
    """Single-descriptor read (no TOCTOU double-open): validates name/path, then reads via O_NOFOLLOW."""
    if not isinstance(rel_name, str) or not rel_name or "/" in rel_name or "\\" in rel_name or ".." in Path(rel_name).parts:
        errors.append(f"{path_label}: unsafe relative fixture path {rel_name!r}")
        return None, None
    if not FILE_RE.match(rel_name):
        errors.append(f"{path_label}: fixture filename must match claim_fixtures[a-z0-9_]*.json, got {rel_name!r}")
        return None, None

    candidate = fixtures_dir / rel_name
    # Containment check on resolved paths before open.
    try:
        resolved_base = fixtures_dir.resolve()
        resolved_candidate = candidate.resolve()
        resolved_candidate.relative_to(resolved_base)
    except Exception:
        errors.append(f"{path_label}: resolved path escapes fixtures_dir: {rel_name}")
        return None, None

    try:
        st_l = os.lstat(candidate)
    except OSError as exc:
        errors.append(f"{path_label}: cannot lstat {rel_name}: {exc}")
        return None, None
    if stat.S_ISLNK(st_l.st_mode):
        errors.append(f"{path_label}: refusing symlink fixture {rel_name}")
        return None, None
    if not stat.S_ISREG(st_l.st_mode):
        errors.append(f"{path_label}: fixture is not a regular file: {rel_name}")
        return None, None

    flags = os.O_RDONLY
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(candidate, flags)
    except OSError as exc:
        errors.append(f"{path_label}: failed to open {rel_name}: {exc}")
        return None, None
    try:
        st_f = os.fstat(fd)
        if not stat.S_ISREG(st_f.st_mode):
            errors.append(f"{path_label}: fixture is not a regular file: {rel_name}")
            return None, None
        # Best-effort inode/device identity check against lstat result.
        try:
            if stat.S_ISREG(st_l.st_mode) and (st_l.st_ino != st_f.st_ino or st_l.st_dev != st_f.st_dev):
                errors.append(f"{path_label}: fixture identity changed during open: {rel_name}")
                return None, None
        except Exception:
            pass
        out = bytearray()
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            out.extend(chunk)
        return candidate, bytes(out)
    finally:
        os.close(fd)


def _canonical_jcs_sha256(parsed: Any) -> str:
    # Deterministic JSON serialization (RFC 8785-like for common cases): sort keys,
    # no insignificant whitespace, UTF-8. Used only when sha256_canonical_jcs is present/enabled.
    canonical = json.dumps(parsed, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _record_count(parsed: Any) -> int | None:
    if isinstance(parsed, list):
        return len(parsed)
    if isinstance(parsed, dict) and isinstance(parsed.get("records"), list):
        return len(parsed["records"])
    return None


def _manifest_entries(manifest: dict[str, Any]) -> tuple[list[Any] | None, str]:
    # Support "entries" (this repo) and "fixtures" (alternate spec name).
    if isinstance(manifest.get("entries"), list):
        return manifest["entries"], "entries"
    if isinstance(manifest.get("fixtures"), list):
        return manifest["fixtures"], "fixtures"
    return None, "entries"


def _load_manifest(manifest_path: Path) -> tuple[dict[str, Any] | None, list[str]]:
    errors: list[str] = []
    try:
        raw = _read_regular_bytes(manifest_path)
    except (OSError, ValueError) as exc:
        return None, [f"manifest: {exc}"]
    if raw.startswith(UTF8_BOM):
        errors.append("manifest: UTF-8 BOM is forbidden")
    try:
        text = raw.decode("utf-8")
        data = json.loads(text, object_pairs_hook=_reject_duplicate_keys)
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        return None, [f"manifest: invalid JSON: {exc}"]
    if not isinstance(data, dict):
        return None, ["manifest: root must be a JSON object"]
    return data, errors


def _atomic_write_json(target: Path, payload: dict[str, Any]) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(target.parent, 0o700)
    except OSError:
        pass
    encoded = (json.dumps(payload, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    fd, tmp_name = tempfile.mkstemp(prefix=".fixtures_manifest_", suffix=".tmp", dir=str(target.parent))
    tmp_path = Path(tmp_name)
    try:
        try:
            os.fchmod(fd, 0o600)
        except OSError:
            pass
        view = memoryview(encoded)
        total = 0
        while total < len(encoded):
            total += os.write(fd, view[total:])
        os.fsync(fd)
        os.close(fd)
        fd = -1
        os.replace(tmp_path, target)
    finally:
        if fd >= 0:
            try:
                os.close(fd)
            except OSError:
                pass
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def _list_disk_fixtures(fixtures_dir: Path) -> list[str]:
    return sorted(
        p.name
        for p in fixtures_dir.iterdir()
        if p.name != MANIFEST_NAME and p.is_file() and FILE_RE.match(p.name)
    )


def _load_schema(schema_path: Path | None, issues: list[dict[str, str]]) -> dict[str, Any] | None:
    if schema_path is None:
        return None
    try:
        raw = _read_regular_bytes(schema_path)
        obj = json.loads(raw.decode("utf-8"), object_pairs_hook=_reject_duplicate_keys)
    except Exception as exc:
        issues.append({"path": "schema", "message": f"failed to load schema {schema_path}: {exc}"})
        return None
    if not isinstance(obj, dict):
        issues.append({"path": "schema", "message": "schema root must be a JSON object"})
        return None
    return obj


def _schema_family_record_id_checks(entry: dict[str, Any], parsed: Any, schema: dict[str, Any] | None, issues: list[dict[str, str]], rel_file: str) -> None:
    """Optional lightweight cross-checks against record payloads and schema hints.

    Note: manifest `fixture_family` is a file-level scenario grouping; record-level
    `metadata.fixture_family` is the schema-level family (e.g. EXP-2023-001).
    We do NOT require them to be equal.
    """
    records: list[Any] = []
    if isinstance(parsed, list):
        records = parsed
    elif isinstance(parsed, dict):
        records = [parsed]

    # Pull schema hints (if provided)
    family_pat = None
    record_id_pat = None
    if isinstance(schema, dict):
        meta_props = ((schema.get("properties") or {}).get("metadata") or {}).get("properties") or {}
        if isinstance(meta_props, dict):
            fam = meta_props.get("fixture_family") or {}
            if isinstance(fam, dict) and isinstance(fam.get("pattern"), str):
                family_pat = re.compile(fam["pattern"])
            rid = meta_props.get("record_id") or {}
            if isinstance(rid, dict) and isinstance(rid.get("pattern"), str):
                record_id_pat = re.compile(rid["pattern"])
        # also top-level record_id pattern
        top_props = schema.get("properties") or {}
        if isinstance(top_props, dict):
            rid_top = top_props.get("record_id") or {}
            if record_id_pat is None and isinstance(rid_top, dict) and isinstance(rid_top.get("pattern"), str):
                record_id_pat = re.compile(rid_top["pattern"])

    for i, rec in enumerate(records):
        if not isinstance(rec, dict):
            continue
        meta = rec.get("metadata")
        meta_family = meta.get("fixture_family") if isinstance(meta, dict) else None
        meta_record_id = meta.get("record_id") if isinstance(meta, dict) else None
        root_record_id = rec.get("record_id")

        # Schema-driven pattern checks (only when schema provided)
        if schema is not None and isinstance(meta_family, str) and family_pat and not family_pat.match(meta_family):
            issues.append({
                "path": f"{rel_file}[{i}].metadata.fixture_family",
                "message": f"metadata.fixture_family {meta_family!r} does not match schema pattern",
            })
        if schema is not None and isinstance(meta_record_id, str) and record_id_pat and not record_id_pat.match(meta_record_id):
            issues.append({
                "path": f"{rel_file}[{i}].metadata.record_id",
                "message": f"metadata.record_id {meta_record_id!r} does not match schema pattern",
            })
        if schema is not None and isinstance(root_record_id, str) and record_id_pat and not record_id_pat.match(root_record_id):
            issues.append({
                "path": f"{rel_file}[{i}].record_id",
                "message": f"record_id {root_record_id!r} does not match schema pattern",
            })

        # Internal consistency: when both present, root record_id must equal metadata.record_id
        if isinstance(root_record_id, str) and isinstance(meta_record_id, str) and root_record_id != meta_record_id:
            issues.append({
                "path": f"{rel_file}[{i}].metadata.record_id",
                "message": f"record_id mismatch (root {root_record_id!r}, metadata {meta_record_id!r})",
            })
        # Internal consistency: record_id should align with fixture_family when both present
        if isinstance(meta_family, str) and isinstance(meta_record_id, str):
            if not (meta_record_id == meta_family or meta_record_id.startswith(meta_family + "-") or meta_record_id.startswith(meta_family)):
                issues.append({
                    "path": f"{rel_file}[{i}].record_id",
                    "message": f"record_id {meta_record_id!r} does not align with metadata.fixture_family {meta_family!r}",
                })


def validate_manifest(fixtures_dir: Path, manifest_path: Path, check_canonical: bool = True, schema_path: Path | None = None) -> list[dict[str, str]]:
    issues: list[dict[str, str]] = []

    def add(path: str, message: str) -> None:
        issues.append({"path": path, "message": message})

    manifest, load_errs = _load_manifest(manifest_path)
    for err in load_errs:
        p, _, msg = err.partition(": ")
        add(p or "manifest", msg or err)
    if manifest is None:
        return issues

    schema = _load_schema(schema_path, issues)

    entries, entries_key = _manifest_entries(manifest)
    required_top = {"manifest_version", "schema_version", "hash_algorithm", "fixtures_dir", entries_key}
    missing_top = sorted(required_top - set(manifest.keys()))
    if missing_top:
        add("manifest", f"missing required keys: {', '.join(missing_top)}")

    for ver_key in ("manifest_version", "schema_version"):
        val = manifest.get(ver_key)
        if not isinstance(val, str) or not SEMVER_RE.match(val):
            add(f"manifest.{ver_key}", "must be semver string X.Y.Z")

    if manifest.get("hash_algorithm") != "sha256":
        add("manifest.hash_algorithm", "must equal 'sha256'")

    if not isinstance(manifest.get("fixtures_dir"), str) or not manifest.get("fixtures_dir"):
        add("manifest.fixtures_dir", "must be a non-empty string")

    if entries is None or not entries:
        add(f"manifest.{entries_key}", "must be a non-empty list")
        return issues

    seen_files: set[str] = set()
    for idx, entry in enumerate(entries):
        ep = f"manifest.{entries_key}[{idx}]"
        if not isinstance(entry, dict):
            add(ep, "entry must be an object")
            continue

        rel_file = entry.get("file")
        if not isinstance(rel_file, str) or not rel_file:
            add(f"{ep}.file", "missing or non-string file")
            continue
        if rel_file in seen_files:
            add(f"{ep}.file", f"duplicate fixture entry: {rel_file}")
            continue
        seen_files.add(rel_file)

        path_errs: list[str] = []
        resolved, raw = _safe_read_child_fixture(fixtures_dir, rel_file, path_errs, f"{ep}.file")
        for pe in path_errs:
            _, _, msg = pe.partition(": ")
            add(f"{ep}.file", msg or pe)
        if resolved is None or raw is None:
            continue

        if raw.startswith(UTF8_BOM):
            add(rel_file, "UTF-8 BOM is forbidden")

        try:
            parsed = json.loads(raw.decode("utf-8"), object_pairs_hook=_reject_duplicate_keys)
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
            add(rel_file, f"invalid JSON: {exc}")
            continue

        actual_sha = hashlib.sha256(raw).hexdigest()
        actual_len = len(raw)

        claimed_sha = entry.get("sha256_raw_utf8")
        if not isinstance(claimed_sha, str) or not HEX64_RE.match(claimed_sha):
            add(f"{ep}.sha256_raw_utf8", "must be 64-char lowercase hex")
        elif not hmac.compare_digest(claimed_sha, actual_sha):
            add(rel_file, f"sha256_raw_utf8 mismatch (expected {claimed_sha}, actual {actual_sha})")

        claimed_len = entry.get("byte_length")
        if not isinstance(claimed_len, int) or isinstance(claimed_len, bool) or claimed_len < 0:
            add(f"{ep}.byte_length", "must be non-negative integer")
        elif claimed_len != actual_len:
            add(rel_file, f"byte_length mismatch (expected {claimed_len}, actual {actual_len})")

        claimed_canonical = entry.get("sha256_canonical_jcs")
        if check_canonical and claimed_canonical is not None:
            if not isinstance(claimed_canonical, str) or not HEX64_RE.match(claimed_canonical):
                add(f"{ep}.sha256_canonical_jcs", "must be 64-char lowercase hex")
            else:
                actual_canon = _canonical_jcs_sha256(parsed)
                if not hmac.compare_digest(claimed_canonical, actual_canon):
                    add(rel_file, f"sha256_canonical_jcs mismatch (expected {claimed_canonical}, actual {actual_canon})")

        claimed_count = entry.get("record_count")
        actual_count = _record_count(parsed)
        if not isinstance(claimed_count, int) or isinstance(claimed_count, bool) or claimed_count < 0:
            add(f"{ep}.record_count", "must be non-negative integer")
        elif actual_count is not None and claimed_count != actual_count:
            add(rel_file, f"record_count mismatch (expected {claimed_count}, actual {actual_count})")

        summary = entry.get("summary")
        if not isinstance(summary, str) or len(summary.strip()) < 10:
            add(f"{ep}.summary", "must be a string of at least 10 characters")

        invariants = entry.get("expected_invariants")
        if not isinstance(invariants, list) or not invariants:
            add(f"{ep}.expected_invariants", "must be a non-empty list")

        _schema_family_record_id_checks(entry, parsed, schema, issues, rel_file)

    # Deterministic ordering
    names = [e.get("file") for e in entries if isinstance(e, dict) and isinstance(e.get("file"), str)]
    if names != sorted(names):
        add(entries_key, "entries must be sorted by file name (run populate to normalize)")

    # Duplicate digest detection (catches accidental copy-paste fixtures)
    seen_digests: dict[str, str] = {}
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        rel_file = entry.get("file")
        dig = entry.get("sha256_raw_utf8")
        if isinstance(rel_file, str) and isinstance(dig, str) and re.fullmatch(r"[0-9a-f]{64}", dig):
            prev = seen_digests.get(dig)
            if prev and prev != rel_file:
                add(rel_file, f"duplicate sha256_raw_utf8 shared with {prev} (possible copy-paste fixture)")
            else:
                seen_digests[dig] = rel_file

    # Orphan/missing-on-disk detection (only claim_fixtures*.json, exclude manifest itself)
    try:
        disk_fixtures = _list_disk_fixtures(fixtures_dir)
    except OSError as exc:
        add("fixtures_dir", f"cannot list fixtures_dir: {exc}")
        disk_fixtures = []

    for name in disk_fixtures:
        if name not in seen_files:
            add(name, "fixture file on disk is missing from fixtures_manifest.json")

    return issues


def populate_manifest(
    fixtures_dir: Path,
    manifest_path: Path,
    update_canonical: bool = False,
    sync_orphans: bool = False,
) -> dict[str, Any]:
    manifest, load_errs = _load_manifest(manifest_path)
    if load_errs or manifest is None:
        raise ValueError("; ".join(load_errs) if load_errs else "Unable to load manifest")

    entries, entries_key = _manifest_entries(manifest)
    if entries is None:
        raise ValueError(f"manifest.{entries_key} must be a list")

    seen_files: set[str] = set()
    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise ValueError(f"manifest.{entries_key}[{idx}] must be an object")
        rel_file = entry.get("file")
        if not isinstance(rel_file, str):
            raise ValueError(f"manifest.{entries_key}[{idx}].file must be a string")
        if rel_file in seen_files:
            raise ValueError(f"duplicate manifest entry: {rel_file}")
        seen_files.add(rel_file)

        errs: list[str] = []
        _resolved, raw = _safe_read_child_fixture(fixtures_dir, rel_file, errs, f"{entries_key}[{idx}].file")
        if errs or raw is None:
            raise ValueError("; ".join(errs))

        if raw.startswith(UTF8_BOM):
            raise ValueError(f"{rel_file}: UTF-8 BOM is forbidden")
        parsed = json.loads(raw.decode("utf-8"), object_pairs_hook=_reject_duplicate_keys)

        entry["sha256_raw_utf8"] = hashlib.sha256(raw).hexdigest()
        entry["byte_length"] = len(raw)
        # Refresh record_count when we can determine it (keeps manifest consistent).
        rc = _record_count(parsed)
        if rc is not None:
            entry["record_count"] = rc
        if update_canonical:
            entry["sha256_canonical_jcs"] = _canonical_jcs_sha256(parsed)

    # Orphan handling: refuse by default, scaffold only with explicit --sync-orphans.
    disk_fixtures = _list_disk_fixtures(fixtures_dir)
    orphans = [name for name in disk_fixtures if name not in seen_files]
    if orphans and not sync_orphans:
        raise ValueError(
            "orphan fixture files missing from manifest (use --sync-orphans to scaffold): "
            + ", ".join(orphans)
        )
    if orphans and sync_orphans:
        for name in orphans:
            errs = []
            _resolved, raw = _safe_read_child_fixture(fixtures_dir, name, errs, f"orphan.{name}")
            if errs or raw is None:
                raise ValueError("; ".join(errs))
            if raw.startswith(UTF8_BOM):
                raise ValueError(f"{name}: UTF-8 BOM is forbidden")
            parsed = json.loads(raw.decode("utf-8"), object_pairs_hook=_reject_duplicate_keys)
            rc = _record_count(parsed)
            stub: dict[str, Any] = {
                "file": name,
                "fixture_family": "pending_sync",
                "record_count": rc if rc is not None else 0,
                "byte_length": len(raw),
                "sha256_raw_utf8": hashlib.sha256(raw).hexdigest(),
                "summary": f"Auto-synced fixture stub for {name}; review metadata.",
                "expected_invariants": ["schema_v1_1_0_conformance"],
                "related_tests": [],
            }
            if update_canonical:
                stub["sha256_canonical_jcs"] = _canonical_jcs_sha256(parsed)
            entries.append(stub)

    # Deterministic order: sort entries by file name.
    entries.sort(key=lambda e: str(e.get("file", "")))
    manifest[entries_key] = entries

    _atomic_write_json(manifest_path, manifest)
    return manifest


def _atomic_write_text(target: Path, text: str) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    encoded = text.encode("utf-8")
    fd, tmp_name = tempfile.mkstemp(prefix=".summary_", suffix=".tmp", dir=str(target.parent))
    tmp_path = Path(tmp_name)
    try:
        try:
            os.fchmod(fd, 0o600)
        except OSError:
            pass
        view = memoryview(encoded)
        total = 0
        while total < len(encoded):
            total += os.write(fd, view[total:])
        os.fsync(fd)
        os.close(fd)
        fd = -1
        os.replace(tmp_path, target)
    finally:
        if fd >= 0:
            try:
                os.close(fd)
            except OSError:
                pass
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def _emit_errors(issues: list[dict[str, str]], summary_file: Path | None) -> None:
    src_dir = Path(__file__).resolve().parent
    if str(src_dir) not in sys.path:
        sys.path.insert(0, str(src_dir))

    formatted: str
    try:
        from validation_summary import format_validation_summary  # type: ignore

        # adapt our {path,message} shape to the formatter's expected shape
        formatted = format_validation_summary(
            [{"path": i.get("path", "$"), "message": i.get("message", str(i))} for i in issues],
            max_per_path=20,
        )
        if not formatted.endswith("\n"):
            formatted += "\n"
    except Exception:
        grouped: dict[str, list[str]] = {}
        for item in issues:
            grouped.setdefault(item.get("path", "$"), []).append(item.get("message", str(item)))
        lines = ["Fixture manifest validation failed:"]
        for path in sorted(grouped):
            lines.append(f"  {path}:")
            for msg in grouped[path]:
                lines.append(f"    - {msg}")
        formatted = "\n".join(lines) + "\n"

    if summary_file is not None:
        _atomic_write_text(summary_file, formatted)
    sys.stderr.write(formatted if formatted.endswith("\n") else formatted + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Populate and verify Health/fixtures/fixtures_manifest.json")
    parser.add_argument("--fixtures-dir", type=Path, default=Path("Health/fixtures"))
    parser.add_argument("--manifest", type=Path, default=None)

    sub = parser.add_subparsers(dest="command", required=True)

    pop_p = sub.add_parser("populate", help="Populate sha256_raw_utf8 and byte_length in manifest")
    pop_p.add_argument("--update-canonical", action="store_true", help="Also recompute sha256_canonical_jcs")
    pop_p.add_argument("--sync-orphans", action="store_true", help="Scaffold manifest entries for on-disk claim_fixtures*.json files missing from manifest (default: refuse)")
    pop_p.add_argument("--json", action="store_true", dest="emit_json", help="Emit JSON status receipt to stdout")

    ver_p = sub.add_parser("verify", help="Validate manifest digests, invariants, and completeness")
    ver_p.add_argument("--skip-canonical", action="store_true", help="Skip sha256_canonical_jcs verification")
    ver_p.add_argument("--summary-file", type=Path, default=None, help="Optional file to write summary")
    ver_p.add_argument("--json", action="store_true", dest="emit_json", help="Emit JSON status receipt to stdout")
    ver_p.add_argument("--schema", type=Path, default=None, help="Optional audit_engine_output.schema.json path for fixture_family/record cross-checks")

    args = parser.parse_args(argv)
    fixtures_dir = args.fixtures_dir or Path("Health/fixtures")
    manifest_path = args.manifest or (fixtures_dir / MANIFEST_NAME)

    if args.command == "populate":
        try:
            manifest = populate_manifest(
                fixtures_dir,
                manifest_path,
                update_canonical=args.update_canonical,
                sync_orphans=args.sync_orphans,
            )
        except Exception as exc:
            sys.stderr.write(f"populate failed: {exc}\n")
            if getattr(args, "emit_json", False):
                sys.stdout.write(json.dumps({"ok": False, "error": str(exc)}) + "\n")
            return 1
        if getattr(args, "emit_json", False):
            entries, key = _manifest_entries(manifest)
            sys.stdout.write(json.dumps({"ok": True, "entries": len(entries or []), "manifest": str(manifest_path)}) + "\n")
        return 0

    issues = validate_manifest(
        fixtures_dir,
        manifest_path,
        check_canonical=not args.skip_canonical,
        schema_path=args.schema,
    )
    if issues:
        _emit_errors(issues, args.summary_file)
        if args.emit_json:
            sys.stdout.write(json.dumps({"ok": False, "error_count": len(issues), "errors": issues}) + "\n")
        return 1

    if args.emit_json:
        sys.stdout.write(json.dumps({"ok": True, "error_count": 0}) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
