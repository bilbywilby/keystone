#!/bin/sh
set -eu
umask 077

# Purpose: Fail-closed preflight before promoting a new MPFS/GPCI/NCCI pack snapshot.
# Use case: Verify prev->current pack diff (manifest/hash/schema/drift) before replacing baseline.
# Example: sh scripts/promote_pack_check.sh --old Health/fixtures/packs_mpfs/prev --new Health/fixtures/packs_mpfs/current --out /tmp/pack_diff.json

OLD=""
NEW=""
OUT="${TMPDIR:-/tmp}/pack_diff_report.json"
EXTRA=""

usage() {
  echo "Usage: sh scripts/promote_pack_check.sh --old PREV_DIR --new CURR_DIR [--out REPORT.json] [-- extra verifier args...]" >&2
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --old) OLD="$2"; shift 2 ;;
    --new) NEW="$2"; shift 2 ;;
    --out) OUT="$2"; shift 2 ;;
    --) shift; break ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown arg: $1" >&2; usage; exit 2 ;;
  esac
done

if [ -z "$OLD" ] || [ -z "$NEW" ]; then
  usage; exit 2
fi

python3 scripts/verify_mpfs_gpci_ncci_pack_diff.py --old "$OLD" --new "$NEW" --out "$OUT" "$@"

echo "PROMOTION PREFLIGHT OK (report: $OUT)"
echo "Next manual step: review report, then copy current -> approved baseline in a reviewed commit."
