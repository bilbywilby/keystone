#!/bin/sh
set -eu
umask 077

# Purpose: Run manifest + leak/guard checks.
# Use case: Maintainer safety check for accidental secrets/PHI patterns and manifest drift.
# Example: sh scripts/verify_manifest_and_leaks.sh
REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$REPO_ROOT"

GUARD_DIR="."
GUARD_PATTERN="test_manifest_and_leak_guard*.py"
if [ -f "tests/test_manifest_and_leak_guard.py" ]; then
    GUARD_DIR="tests"
elif [ -f "Health/tests/test_manifest_and_leak_guard.py" ]; then
    GUARD_DIR="Health/tests"
fi

echo "== manifest/leak guard =="
python3 -m unittest discover -s "$GUARD_DIR" -p "$GUARD_PATTERN" -v
