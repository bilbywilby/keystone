#!/usr/bin/env python3
"""Fail-closed stdlib canary for PII leakage and optional salt permissions.

Purpose:
  - Scan repo artifacts for obvious PII/secret leakage (fail closed).
  - Optionally verify audit salt file permissions when configured.

Use case:
  Run before fold-in/release to catch accidental raw PII or unsafe salt mode.

Notes:
  - stdlib-only, no network.
  - Salt check is enforced when PA_AUDIT_SALT_PATH is set or the salt file exists.
    Missing default salt is reported as skipped (this repo has no salt by default).
"""

from __future__ import annotations

import argparse
import os
import re
import stat
import sys
from pathlib import Path

DEFAULT_SCAN_EXTS = {".jsonl", ".json", ".html", ".htm", ".txt", ".log", ".md", ".py", ".sh", ".js"}
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", "node_modules"}

PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("ssn_pattern", re.compile(r"\b(?!000|666|9\d\d)\d{3}-(?!00)\d{2}-(?!0000)\d{4}\b")),
    ("raw_pii_key", re.compile(r'(?i)"(?:ssn|social_security|member_id|mrn|dob|date_of_birth|patient_name|subscriber_name)"\s*:\s*"[^"]+"')),
    ("email_literal", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("phone_literal", re.compile(r"\b(?:\+1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}\b")),
)

# Narrow allowlist: verified public consumer helplines referenced in repo docs.
# Do NOT add personal numbers. Keep this list minimal and auditable.
PUBLIC_PHONE_ALLOWLIST = {
    "18665504355",  # PA DHS/COMPASS Consumer Service Center
    "18448448040",  # Pennie Customer Service
    "18006334227",  # Medicare (1-800-MEDICARE)
    "18778394782",  # PA DHS outreach automated calls
    "18009853059",  # CMS No Surprises Help Desk
}

# Canonical fake/example values used in docs demonstrating redaction detection.
# These are not real PII.
EXAMPLE_VALUE_ALLOWLIST = {
    "123-45-6789",       # common fake SSN used in docs/examples
    "test@example.com",  # RFC-reserved example email
}


def _digits(s: str) -> str:
    return re.sub(r"\D", "", s)


def check_salt_permissions(salt_path: Path, *, required: bool) -> list[str]:
    errors: list[str] = []
    try:
        lst = os.lstat(salt_path)
    except OSError as exc:
        if required:
            return [f"salt_missing_or_unreadable: {salt_path} ({exc})"]
        return []
    if stat.S_ISLNK(lst.st_mode):
        return [f"salt_symlink_forbidden: {salt_path}"]
    if not stat.S_ISREG(lst.st_mode):
        errors.append(f"salt_not_regular_file: {salt_path}")
    uid = getattr(os, "geteuid", lambda: -1)()
    if uid != -1 and lst.st_uid != uid:
        errors.append(f"salt_owner_mismatch: expected uid={uid}, got uid={lst.st_uid}")
    mode = stat.S_IMODE(lst.st_mode)
    if mode != 0o600:
        errors.append(f"salt_mode_invalid: expected 0600, got {mode:04o}")
    return errors


def _read_nofollow(path: Path) -> str | None:
    flags = os.O_RDONLY | (os.O_NOFOLLOW if hasattr(os, "O_NOFOLLOW") else 0)
    try:
        fd = os.open(str(path), flags)
    except OSError:
        return None
    with os.fdopen(fd, "r", encoding="utf-8", errors="replace") as handle:
        return handle.read()


def scan_paths_for_pii(roots: list[Path]) -> list[str]:
    findings: list[str] = []
    for root in roots:
        if not root.exists():
            continue
        candidates = [root] if root.is_file() else sorted(root.rglob("*"))
        for path in candidates:
            if any(part in SKIP_DIRS for part in path.parts):
                continue
            if path.is_symlink() or not path.is_file():
                continue
            if path.suffix.lower() not in DEFAULT_SCAN_EXTS:
                continue
            if path.name == "pii_salt_canary.py":
                continue
            content = _read_nofollow(path)
            if content is None:
                findings.append(f"unreadable_artifact: {path}")
                continue
            for lineno, line in enumerate(content.splitlines(), start=1):
                # skip scrubbed/tokenized markers
                if "hmac_sha256_" in line or '"claim_token": "tok_' in line:
                    continue
                # skip this canary's own pattern definitions
                if "PATTERNS" in line or "re.compile" in line:
                    continue
                for label, rx in PATTERNS:
                    m = rx.search(line)
                    if not m:
                        continue
                    matched = m.group(0)
                    if label == "phone_literal":
                        d = _digits(matched)
                        if d in PUBLIC_PHONE_ALLOWLIST or (len(d) == 10 and "1" + d in PUBLIC_PHONE_ALLOWLIST):
                            continue
                    if matched in EXAMPLE_VALUE_ALLOWLIST:
                        continue
                    findings.append(f"pii_canary_hit: {path}:{lineno} [{label}]")
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check optional salt mode and scan for PII.")
    parser.add_argument("--salt-path", type=Path, default=Path(os.environ.get("PA_AUDIT_SALT_PATH", "~/.pa_audit_salt")).expanduser())
    parser.add_argument("--scan-path", action="append", dest="scan_paths", type=Path, default=[])
    parser.add_argument("--require-salt", action="store_true", help="Fail if salt file is missing/unreadable.")
    args = parser.parse_args(argv)

    required = args.require_salt or bool(os.environ.get("PA_AUDIT_SALT_PATH"))
    salt_errors = check_salt_permissions(args.salt_path, required=required)
    scan_roots = args.scan_paths or [Path("Health/fixtures"), Path("Health/resources"), Path("docs"), Path("app")]
    pii_findings = scan_paths_for_pii(scan_roots)
    failures = salt_errors + pii_findings
    if failures:
        for item in failures:
            print(f"FAIL: {item}", file=sys.stderr)
        return 1
    salt_state = "checked" if (required or args.salt_path.exists()) else "skipped-missing-default"
    print(f"OK: salt={args.salt_path} ({salt_state}) scanned={len(scan_roots)} root(s), pii_hits=0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
