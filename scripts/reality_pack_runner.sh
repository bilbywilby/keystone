#!/bin/sh
set -eu
umask 077

# Purpose: Run representative real-world fixtures through case-audit flow (smoke regression).
# Use case: Quick confidence check before sharing changes.
# Example: sh scripts/reality_pack_runner.sh

REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$REPO_ROOT"
TMPDIR="${TMPDIR:-/tmp}"
BASE="$TMPDIR/keystone_reality_pack_$$"
mkdir -p "$BASE"
trap 'rm -rf "$BASE"' EXIT INT TERM

FIXTURES="Health/fixtures/claim_fixtures_clean_pass.json Health/fixtures/claim_fixtures_nsa_oon.json Health/fixtures/claim_fixtures_missing_info_denial.json Health/fixtures/claim_fixtures_auth_denial.json"
pass=0; fail=0
for f in $FIXTURES; do
  if [ ! -f "$f" ]; then echo "SKIP missing $f"; continue; fi
  name=$(basename "$f" .json)
  out="$BASE/$name"
  if sh scripts/run_case_audit.sh "$f" --out-dir "$out" >/dev/null 2>&1; then
    echo "OK   $f"
    pass=$((pass+1))
  else
    echo "FAIL $f"
    fail=$((fail+1))
  fi
  # bundle manifest should exist
  if [ ! -f "$out/bundle/bundle_manifest.json" ]; then
    echo "FAIL missing bundle manifest for $f"
    fail=$((fail+1))
  fi
done

echo "summary: pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
