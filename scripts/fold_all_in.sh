#!/bin/sh
# Purpose: One-command "fold all in" maintainer pass (scaffold/checks/manifest/tests).
# Use case: Before release or after adding files/fixtures/scripts, run this to verify everything is integrated.
# Safety: stdlib-only, read-only checks except manifest refresh when explicitly requested.
# Example:
#   sh scripts/fold_all_in.sh
#   sh scripts/fold_all_in.sh --refresh-manifest
set -eu
umask 077

REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$REPO_ROOT"

REFRESH=0
if [ "${1:-}" = "--refresh-manifest" ]; then
  REFRESH=1
fi

echo "== Keystone fold-all-in =="
echo "repo: $REPO_ROOT"

echo ""
echo "[1/7] PII/salt canary (fail-closed scan)"
python3 scripts/pii_salt_canary.py --scan-path Health/fixtures --scan-path Health/resources --scan-path docs --scan-path app

echo ""
echo "[2/7] Validate fixture JSONs"
sh scripts/validate_all_fixtures.sh

echo ""
echo "[3/7] Verify fixture manifest (read-only)"
python3 Health/src/fixtures_manifest_tool.py verify --json >/dev/null
echo "ok (manifest verify)"

echo ""
echo "[4/7] Run manifest negative tests"
sh scripts/run_manifest_negative_tests.sh

echo ""
echo "[5/7] Run full unit tests"
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="Health:Health/src" python3 -m unittest discover -s Health/tests -p "test_*.py"

echo ""
echo "[6/7] Run manifest/leak guard"
python3 -m unittest tests.test_manifest_and_leak_guard -v

echo ""
echo "[7/7] Validate wiki"
sh scripts/sync_wiki.sh --validate-only

if [ "$REFRESH" -eq 1 ]; then
  echo ""
  echo "[extra] Refresh MANIFEST.sha256 (explicitly requested)"
  sh scripts/refresh_manifest.sh
fi

echo ""
echo "FOLD-ALL-IN PASSED"
