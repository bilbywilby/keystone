#!/bin/sh
set -eu
umask 077

# Purpose: Friendly wrapper for PA appeal deadline calculator.
# Usage: sh scripts/deadline_quick.sh --profile medicaid_fair_hearing --notice-date 2026-07-10 --presumed-received

REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$REPO_ROOT"

if [ "$#" -lt 1 ]; then
  echo "Usage: sh scripts/deadline_quick.sh --profile PROFILE --notice-date YYYY-MM-DD [--presumed-received]"
  echo "Profiles: medicaid_fair_hearing, chip_fair_hearing, marketplace_internal_appeal, marketplace_external_review"
  exit 2
fi

python3 scripts/pa_appeal_deadlines.py "$@"
