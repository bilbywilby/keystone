#!/bin/sh
set -eu

if [ $# -lt 1 ]; then
  echo "Usage: sh scripts/make_report.sh INPUT.json [OUTPUT.md]"
  echo "Example: sh scripts/make_report.sh Health/fixtures/claim_fixtures_nsa_oon.json /tmp/my-report.md"
  exit 2
fi

INPUT="$1"
OUTPUT="${2:-${INPUT%.json}.report.md}"
python3 Health/src/make_plain_report.py "$INPUT" -o "$OUTPUT"
echo "Open or print: $OUTPUT"
