#!/bin/sh
set -eu
umask 077

# Purpose: One-command friendly check (runs key checks + plain-English output).
# Use case: "Just make sure this works" for Peepaw/Meemaw.
# Example: sh scripts/peepaw_meemaw_check.sh
REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$REPO_ROOT"
TMPDIR="${TMPDIR:-/tmp}"
cleanup() { rm -f "$TMPDIR/keystone_manifest_check.json" "$TMPDIR/keystone_manifest_check.err" "$TMPDIR/keystone_schema_tests.txt" "$TMPDIR/keystone_guard.txt" "$TMPDIR/keystone_wiki_check.txt"; }
trap cleanup EXIT INT TERM

echo ""
echo "========================================="
echo "  Keystone Health - Easy Check"
echo "  (Peepaw & Meemaw mode)"
echo "========================================="
echo ""
echo "Step 1/3: Checking project files are safe and unchanged..."
python3 Health/src/fixtures_manifest_tool.py verify --json >${TMPDIR:-/tmp}/keystone_manifest_check.json 2>${TMPDIR:-/tmp}/keystone_manifest_check.err || {
  echo "  [PROBLEM] Project file check failed."
  echo "  Show this to someone you trust:"
  cat ${TMPDIR:-/tmp}/keystone_manifest_check.err 2>/dev/null || true
  exit 1
}
echo "  [OK] Project files look good."
echo ""

echo "Step 2/3: Checking example claim files..."
PYTHONPATH="Health:Health/src" python3 -m unittest discover -s Health/tests -p "test_claim_fixtures_schema.py" -v >${TMPDIR:-/tmp}/keystone_schema_tests.txt 2>&1 || {
  echo "  [PROBLEM] Example claim checks failed."
  tail -20 ${TMPDIR:-/tmp}/keystone_schema_tests.txt 2>/dev/null || true
  exit 1
}
echo "  [OK] Example claim files look good."
echo ""

echo "Step 3/4: Checking the easy app file..."
if [ -f "app/index.html" ]; then
  echo "  [OK] Easy app is here (app/index.html)."
else
  echo "  [PROBLEM] app/index.html is missing."
  exit 1
fi
echo ""

echo "Step 4/5: Checking wiki/help pages..."
sh scripts/verify_wiki.sh >"$TMPDIR/keystone_wiki_check.txt" 2>&1 || {
  echo "  [PROBLEM] Wiki/help page check failed."
  tail -20 "$TMPDIR/keystone_wiki_check.txt" 2>/dev/null || true
  exit 1
}
echo "  [OK] Wiki/help pages look good."
echo ""

echo "Step 5/5: Checking the main safety guard..."
python3 -m unittest test_manifest_and_leak_guard -v >${TMPDIR:-/tmp}/keystone_guard.txt 2>&1 || {
  echo "  [PROBLEM] Safety guard failed."
  tail -20 ${TMPDIR:-/tmp}/keystone_guard.txt 2>/dev/null || true
  exit 1
}
echo "  [OK] Safety guard passed."
echo ""

echo "========================================="
echo "  ALL CHECKS PASSED"
echo "========================================="
echo ""
echo "What this means:"
echo "  - The project files are intact."
echo "  - The example claim checks are working."
echo ""
echo "Next steps:"
echo "  - Check one file: sh scripts/check_my_file.sh YOUR_FILE.json"
echo "  - Read START_HERE.md for plain instructions."
echo "  - Read EXPLAINED_FOR_FAMILY.md for what everything means."
echo "  - See checklist: Health/resources/appeal_checklist_reference.json"
echo ""
