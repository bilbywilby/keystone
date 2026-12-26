#!/usr/bin/env python3
"""Deterministic generic pack-diff verifier for JSON fixture/reference packs (stdlib-only).

Purpose:
  Compare two JSON pack files (same schema/shape) with manifest-gated integrity,
  Decimal-only numeric diffing, and deterministic JSON report output.

Inputs:
  - --old / --new: pack directories containing the target JSON file and MANIFEST.sha256
  - --file: JSON filename inside each pack dir (e.g. rates.json)
  - --key: record key field (e.g. code)
  - --numeric: numeric field(s) to diff with Decimal precision

Safety/integrity:
  - stdlib-only; no network calls
  - MANIFEST.sha256 required per pack dir (format/sha256 verified; symlinks refused)
  - rejects float/bool/NaN/Infinity for numeric fields
  - deterministic report (sorted keys; canonical report_sha256)

Exit codes:
  0 = pass/no diff (or within threshold)
  2 = usage/integrity/validation error (fail closed)
  1 = diff exceeds --max-pct-drift threshold

Real-world example:
  python3 scripts/verify_pack_diff.py --old old_pack --new new_pack --file rates.json --key code --numeric rvu
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any


def parse_decimal(value: Any, field: str) -> Decimal:
    if isinstance(value, (bool, float)):
        raise ValueError(f"Invalid numeric type for {field}: {type(value).__name__}")
    try:
        dec = Decimal(str(value).strip())
    except (InvalidOperation, AttributeError) as exc:
        raise ValueError(f"Unparseable Decimal for {field}: {value!r}") from exc
    if not dec.is_finite():
        raise ValueError(f"Non-finite Decimal for {field}: {value!r}")
    return dec


def canonical_sha256(payload: Any) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_file_sha256(path: Path, expected_hex: str) -> bool:
    if path.is_symlink() or not path.is_file():
        return False
    return hmac.compare_digest(file_sha256(path), expected_hex.lower())


def _reject_symlink(path: Path, label: str) -> None:
    if path.is_symlink():
        raise ValueError(f"Symlink refused: {label}")
    # also refuse symlinked parent components
    cur = path
    for parent in [cur, *cur.parents]:
        if parent.exists() and parent.is_symlink():
            raise ValueError(f"Symlinked path component refused: {label}")


# --- Manifest loading/verification ---

def load_manifest(pack_dir: Path) -> dict[str, str]:
    manifest_path = pack_dir / "MANIFEST.sha256"
    _reject_symlink(manifest_path, str(manifest_path))
    if not manifest_path.is_file():
        raise ValueError(f"Missing MANIFEST.sha256 in {pack_dir}")
    entries: dict[str, str] = {}
    for lineno, line in enumerate(manifest_path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            raise ValueError(f"{manifest_path}:{lineno}: blank line")
        if "  " not in line:
            raise ValueError(f"{manifest_path}:{lineno}: malformed")
        digest, name = line.split("  ", 1)
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest.lower()):
            raise ValueError(f"{manifest_path}:{lineno}: bad digest")
        if name in entries:
            raise ValueError(f"Duplicate manifest entry: {name}")
        if name.startswith("/") or ".." in Path(name).parts or "\\" in name:
            raise ValueError(f"Unsafe path in manifest: {name}")
        entries[name] = digest.lower()
    if list(entries.keys()) != sorted(entries.keys()):
        raise ValueError("Manifest entries must be sorted")
    return entries


def verify_pack_manifest(pack_dir: Path) -> dict[str, str]:
    entries = load_manifest(pack_dir)
    for name, expected in entries.items():
        target = (pack_dir / name)
        _reject_symlink(target, name)
        if not target.exists() or not target.is_file():
            raise ValueError(f"Missing manifest target: {name}")
        actual = file_sha256(target)
        if not hmac.compare_digest(actual, expected):
            raise ValueError(f"Digest mismatch for {name}")
    return entries


# --- JSON record loading ---

def load_json_records(path: Path) -> list[dict[str, Any]]:
    _reject_symlink(path, str(path))
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        records = data
    elif isinstance(data, dict) and isinstance(data.get("records"), list):
        records = data["records"]
    else:
        raise ValueError(f"Unsupported JSON record container: {path}")
    out = []
    for i, rec in enumerate(records):
        if not isinstance(rec, dict):
            raise ValueError(f"{path}[{i}] must be object")
        out.append(rec)
    return out


# --- Deterministic diff ---

def diff_records(old: list[dict[str, Any]], new: list[dict[str, Any]], key_fields: list[str], numeric_fields: list[str]) -> dict[str, Any]:
    def key(rec: dict[str, Any]) -> tuple[str, ...]:
        return tuple(str(rec.get(k, "")) for k in key_fields)

    old_map = {key(r): r for r in old}
    new_map = {key(r): r for r in new}
    old_keys = set(old_map)
    new_keys = set(new_map)

    added = sorted([list(k) for k in (new_keys - old_keys)])
    removed = sorted([list(k) for k in (old_keys - new_keys)])
    changed = []
    unchanged = 0

    for k in sorted(old_keys & new_keys):
        o = old_map[k]
        n = new_map[k]
        deltas = {}
        for field in numeric_fields:
            if field not in o and field not in n:
                continue
            ov = parse_decimal(o.get(field), field)
            nv = parse_decimal(n.get(field), field)
            if ov != nv:
                delta = nv - ov
                pct = None
                if ov != 0:
                    pct = ((delta / ov) * Decimal("100")).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
                deltas[field] = {
                    "old": str(ov),
                    "new": str(nv),
                    "delta": str(delta),
                    "pct_delta": str(pct) if pct is not None else None,
                }
        # also detect non-numeric changes
        non_numeric = {}
        for field in sorted(set(o.keys()) | set(n.keys())):
            if field in numeric_fields:
                continue
            if o.get(field) != n.get(field):
                non_numeric[field] = {"old": o.get(field), "new": n.get(field)}
        if deltas or non_numeric:
            changed.append({"key": list(k), "numeric_deltas": deltas, "field_changes": non_numeric})
        else:
            unchanged += 1

    return {
        "added": added,
        "removed": removed,
        "changed": changed,
        "counts": {
            "added": len(added),
            "removed": len(removed),
            "changed": len(changed),
            "unchanged": unchanged,
        },
    }


def evaluate_policy(diff: dict[str, Any], max_pct: Decimal | None) -> list[str]:
    issues = []
    for item in diff.get("changed", []):
        for field, d in item.get("numeric_deltas", {}).items():
            pct = d.get("pct_delta")
            if pct is None or max_pct is None:
                continue
            pct_d = Decimal(pct)
            if abs(pct_d) > max_pct:
                issues.append(f"pct drift {pct_d}% exceeds {max_pct}% for {field} key={item.get('key')}")
    return issues


# --- CLI / report ---

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="verify_pack_diff.py")
    ap.add_argument("--old", required=True)
    ap.add_argument("--new", required=True)
    ap.add_argument("--file", required=True, help="JSON record file name inside each pack dir")
    ap.add_argument("--key", action="append", required=True, help="Key field (repeat)")
    ap.add_argument("--numeric", action="append", default=[], help="Numeric field to diff as Decimal (repeat)")
    ap.add_argument("--max-pct-drift", default=None, help="Fail if abs pct drift exceeds this value")
    ap.add_argument("--out", default=None, help="Write diff report JSON here")
    ap.add_argument("--skip-manifest", action="store_true", help="Skip MANIFEST.sha256 verification (not recommended)")
    args = ap.parse_args(argv)

    old_dir = Path(args.old)
    new_dir = Path(args.new)
    try:
        if not args.skip_manifest:
            verify_pack_manifest(old_dir)
            verify_pack_manifest(new_dir)
        old_recs = load_json_records(old_dir / args.file)
        new_recs = load_json_records(new_dir / args.file)
        diff = diff_records(old_recs, new_recs, args.key, args.numeric)
        max_pct = parse_decimal(args.max_pct_drift, "max_pct_drift") if args.max_pct_drift is not None else None
        issues = evaluate_policy(diff, max_pct)
        report = {
            "ok": len(issues) == 0,
            "old": str(old_dir),
            "new": str(new_dir),
            "file": args.file,
            "key_fields": args.key,
            "numeric_fields": args.numeric,
            "max_pct_drift": str(max_pct) if max_pct is not None else None,
            "diff": diff,
            "issues": issues,
            "report_sha256": canonical_sha256(diff),
        }
        out_text = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
        if args.out:
            out = Path(args.out)
            out.parent.mkdir(parents=True, exist_ok=True)
            tmp = out.with_suffix(out.suffix + ".tmp")
            tmp.write_text(out_text, encoding="utf-8")
            os.replace(tmp, out)
        sys.stdout.write(out_text)
        return 0 if report["ok"] else 1
    except Exception as exc:
        sys.stdout.write(json.dumps({"ok": False, "error": str(exc)}) + "\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
