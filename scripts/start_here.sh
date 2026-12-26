#!/bin/sh
set -eu
umask 077

# Purpose: One-command friendly start (Peepaw/Meemaw). Runs case audit and tells you where the printable packet is.
# Usage:
#   sh scripts/start_here.sh Health/fixtures/claim_fixtures_nsa_oon.json
#   sh scripts/start_here.sh my_claim.json --unknowns my_unknowns.jsonl

REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$REPO_ROOT"

if [ "$#" -lt 1 ]; then
  echo "Keystone Health — Start Here"
  echo ""
  echo "Use this with a claim JSON file:"
  echo "  sh scripts/start_here.sh Health/fixtures/claim_fixtures_nsa_oon.json"
  echo ""
  echo "Optional: add an unknowns ledger:"
  echo "  sh scripts/start_here.sh my_claim.json --unknowns my_unknowns.jsonl"
  echo ""
  echo "Output: a printable case packet (HTML) you can open and Print/Save as PDF."
  exit 2
fi

CLAIM="$1"; shift
OUT_DIR="${KEYSTONE_OUT_DIR:-${TMPDIR:-/tmp}/keystone_case_out_$(date +%Y%m%d_%H%M%S)}"
mkdir -p "$OUT_DIR"

echo "== Keystone Health: Start Here =="
echo "This runs a local check (no upload) and makes a printable packet."
echo ""

# Run audit (it will create report/receipt/packet/bundle)
if sh scripts/run_case_audit.sh "$CLAIM" --out-dir "$OUT_DIR" "$@"; then
  :
else
  rc=$?
  echo ""
  echo "Packet/report files are still saved in: $OUT_DIR"
  echo "Open: $OUT_DIR/case_packet.html"
  exit "$rc"
fi

echo ""
echo "Next: open this file and click 'Print / Save as PDF':"
echo "  $OUT_DIR/case_packet.html"
