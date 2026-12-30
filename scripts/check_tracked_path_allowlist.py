#!/usr/bin/env python3
"""Fail-closed allowlist check for tracked repo paths (stdlib-only, read-only).

Purpose:
  Prevent accidental tracked scratch/artifact files from slipping into the repo/manifest.
Use case:
  python3 scripts/check_tracked_path_allowlist.py
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Explicit allowed tracked top-level paths/prefixes. Update intentionally when adding new surfaces.
ALLOWED_EXACT = {
    ".editorconfig",
    ".gitattributes",
    ".gitignore",
    "CONTRIBUTING.md",
    "EXPLAINED_FOR_FAMILY.md",
    "HANDOVER.json",
    "LICENSE",
    "MANIFEST.sha256",
    "Makefile",
    "PROJECT_GUIDE.md",
    "PROJECT_INDEX.md",
    "README.md",
    "SECURITY.md",
    "START_HERE.md",
    "keystone_health_audit_engine_apa.md",
    "playwright.config.mjs",
    "pytest.ini",
    "scaffold_wildcards.sh",
    "test_manifest_and_leak_guard.py",
}
ALLOWED_PREFIXES = (
    ".antigem/",
    ".github/",
    "Health/",
    "app/",
    "briefings/",
    "config/",
    "docs/",
    "examples/",
    "fixtures/",
    "folded_sources/",
    "keystone-health-ui/",
    "keystone_dispute/",
    "profile/",
    "scripts/",
    "src/",
    "templates/",
    "tests/",
    "ui/",
    "wildcards/",
)

# Deny obvious junk even if somehow under an allowed prefix.
DENY_CONTAINS = ("/__pycache__/",)
DENY_SUFFIXES = (".pyc", ".pyo", ".DS_Store", ".tmp", ".swp")


def is_allowed(path: str) -> bool:
    if path in ALLOWED_EXACT:
        return True
    return any(path.startswith(prefix) for prefix in ALLOWED_PREFIXES)


def main(argv=None) -> int:
    proc = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=False)
    if proc.returncode != 0:
        print(json.dumps({"ok": False, "error": "git ls-files failed", "stderr": proc.stderr.decode("utf-8", errors="replace")[-500:]}))
        return 2
    paths = [p for p in proc.stdout.decode("utf-8", errors="replace").split("\x00") if p]
    unexpected = []
    denied = []
    for p in paths:
        norm = p.replace("\\", "/")
        if not is_allowed(norm):
            unexpected.append(norm)
        if any(seg in norm for seg in DENY_CONTAINS) or norm.endswith(DENY_SUFFIXES) or Path(norm).name == ".DS_Store":
            denied.append(norm)
    ok = not unexpected and not denied
    out = {
        "ok": ok,
        "tracked_count": len(paths),
        "unexpected_count": len(unexpected),
        "denied_count": len(denied),
        "unexpected": unexpected[:100],
        "denied": denied[:100],
    }
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
