#!/bin/sh
set -eu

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
python3 Health/src/validate_audit_json.py "$FILE" || true
echo "----------------------------------------"
echo ""
echo "Plain-English summary:"
echo ""
python3 Health/src/plain_english_summary.py "$FILE"
echo ""
