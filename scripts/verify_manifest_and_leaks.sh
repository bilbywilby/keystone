#!/bin/sh
set -eu
umask 077

# Purpose: Run manifest + leak/guard checks.
# Use case: Maintainer safety check for accidental secrets/PHI patterns and manifest drift.
# Example: sh scripts/verify_manifest_and_leaks.sh
REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$REPO_ROOT"

echo "== manifest/leak guard =="
python3 -m unittest test_manifest_and_leak_guard -v
