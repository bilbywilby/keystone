#!/usr/bin/env python3
"""Validate the bilbywilby GitHub workspace.

Checks YAML/JSON/TOML syntax, unresolved placeholders outside templates/,
POSIX permissions, obvious secrets, and MANIFEST.sha256 integrity.
"""

from __future__ import annotations

import hashlib
import json
import re
import stat
import sys
import tomllib
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", "__pycache__"}

PLACEHOLDER = re.compile(r"\{\{[A-Z_]+\}\}")
# Files that intentionally contain placeholder syntax: the manifest records
# template paths, and the bootstrap script defines the substitutions.
PLACEHOLDER_ALLOWLIST = {"MANIFEST.sha256", "scripts/bootstrap_repo.sh"}
SECRET_PATTERNS = (
    re.compile(r"BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}"),
    re.compile(r"\bA" + r"KIA[0-9A-Z]{16}\b"),
    re.compile(r"\bsk_live_[A-Za-z0-9]{16,}\b"),
)

errors: list[str] = []


def error(message: str) -> None:
    errors.append(message)


def iter_files() -> list[Path]:
    files: list[Path] = []
    for path in sorted(ROOT.rglob("*")):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.is_file() and not path.is_symlink():
            files.append(path)
    return files


def check_syntax(path: Path) -> None:
    try:
        if path.suffix in {".yml", ".yaml"}:
            yaml.safe_load(path.read_text(encoding="utf-8"))
        elif path.suffix == ".json":
            json.loads(path.read_text(encoding="utf-8"))
        elif path.suffix == ".toml":
            tomllib.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001 - report any parse failure
        error(f"{path.relative_to(ROOT)}: {exc}")


def check_placeholders(path: Path) -> None:
    rel = path.relative_to(ROOT).as_posix()
    if rel in PLACEHOLDER_ALLOWLIST or "templates" in path.parts:
        return
    text = path.read_text(encoding="utf-8", errors="replace")
    if PLACEHOLDER.search(text):
        error(f"{rel}: unresolved placeholder outside templates/")


def check_permissions(path: Path) -> None:
    mode = stat.S_IMODE(path.stat().st_mode)
    if mode & 0o077:
        error(f"{path.relative_to(ROOT)}: mode {mode:04o} grants group/other access")


def check_secrets(path: Path) -> None:
    text = path.read_text(encoding="utf-8", errors="replace")
    for pattern in SECRET_PATTERNS:
        if pattern.search(text):
            error(f"{path.relative_to(ROOT)}: possible secret matching {pattern.pattern!r}")


def check_manifest() -> None:
    manifest = ROOT / "MANIFEST.sha256"
    if not manifest.is_file():
        error("MANIFEST.sha256 is missing")
        return
    for lineno, line in enumerate(manifest.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        digest, sep, rel_path = line.partition("  ")
        if not sep or len(digest) != 64:
            error(f"MANIFEST.sha256:{lineno}: malformed entry")
            continue
        target = ROOT / rel_path
        if not target.is_file():
            error(f"MANIFEST.sha256:{lineno}: missing {rel_path}")
            continue
        actual = hashlib.sha256(target.read_bytes()).hexdigest()
        if actual != digest.lower():
            error(f"MANIFEST.sha256:{lineno}: FAILED {rel_path}")


def main() -> int:
    files = iter_files()
    for path in files:
        check_syntax(path)
        check_placeholders(path)
        check_permissions(path)
        check_secrets(path)
    check_manifest()

    if errors:
        for message in errors:
            print(f"ERROR: {message}", file=sys.stderr)
        return 1

    print(f"OK: {len(files)} files validated; manifest verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
