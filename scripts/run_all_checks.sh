#!/bin/sh
# run_all_checks.sh — full local integrity gate (stdlib-only, read-only checks).
# Purpose: one command for maintainers before commit/push.
# Runs: manifest gate + full Health unit tests + manifest/leak guard + wiki validation.
# Exit: non-zero on any failure (fail closed).
# Example:
#   PYTHONDONTWRITEBYTECODE=1 sh scripts/run_all_checks.sh
set -eu
umask 077

REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$REPO_ROOT"

echo "== manifest verify =="
python3 Health/src/fixtures_manifest_tool.py verify --json

echo "== gate =="
sh scripts/verify_manifest_gate.sh

echo "== full test suite =="
PYTHONPATH="Health:Health/src" python3 -m unittest discover -s Health/tests -p "test_*.py" -v

echo "== manifest/leak guard =="
python3 -m unittest test_manifest_and_leak_guard -v

echo "== tracked path allowlist =="
python3 scripts/check_tracked_path_allowlist.py

echo "== wiki validation =="
sh scripts/verify_wiki.sh

echo "== pa briefing snapshot/sync check =="
python3 scripts/check_pa_briefing.py --as-of 2026-12-26

echo "== pa source digest verification =="
python3 scripts/verify_pa_source_digests.py --manifest briefings/pa-health-public/source_digests.json --require-snapshot-coverage

echo "ALL CHECKS PASSED"
