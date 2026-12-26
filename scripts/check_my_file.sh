#!/bin/sh
set -eu
umask 077

# Purpose: Validate one JSON file and print a plain-English summary (safe, no PHI).
# Use case: "I have one claim/bill JSON file — tell me what it means."
# Example: sh scripts/check_my_file.sh Health/fixtures/claim_fixtures_missing_info_denial.json
REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$REPO_ROOT"

if [ $# -lt 1 ]; then
  echo "Usage: sh scripts/check_my_file.sh YOUR_FILE.json"
  echo ""
  echo "Example:"
  echo "  sh scripts/check_my_file.sh Health/fixtures/claim_fixtures_nsa_oon.json"
  exit 2
fi

FILE="$1"
if [ ! -f "$FILE" ]; then
  echo "Could not find file: $FILE"
  exit 1
fi

echo ""
echo "Checking file: $FILE"
echo "----------------------------------------"
set +e
python3 Health/src/validate_audit_json.py "$FILE"
VAL_RC=$?
set -e
echo "----------------------------------------"
if [ "$VAL_RC" -ne 0 ]; then
  echo ""
  echo "Note: If this says SHAPE_UNSUPPORTED, it may be a raw claim file (not an audit-result file)."
  echo "The plain-English summary below can still help."
fi
echo ""
echo "Plain-English summary:"
echo ""
python3 Health/src/plain_english_summary.py "$FILE"
echo ""
