#!/usr/bin/env bash
set -euo pipefail
umask 077
export PYTHONDONTWRITEBYTECODE=1 LC_ALL=C

# One-command reviewer packet: lint letter + redact JSON + add deadlines ICS + manifest.
# Usage:
#   scripts/reviewer_packet_onecmd.sh OUT_DIR REFERENCES.csv LETTER.md [DEADLINE_JSON] [CLAIM_JSON]
OUT_DIR="${1:?out_dir required}"
REFERENCES="${2:?REFERENCES.csv required}"
LETTER="${3:?letter .md required}"
DEADLINE_JSON="${4:-}"
CLAIM_JSON="${5:-}"

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ARGS=(python3 "$ROOT/scripts/bundle_reviewer_packet.py" --out-dir "$OUT_DIR" --references "$REFERENCES")
if [ -n "$DEADLINE_JSON" ]; then
  ARGS+=(--deadline-json "$DEADLINE_JSON")
fi
ARGS+=("$LETTER")
if [ -n "$CLAIM_JSON" ]; then
  ARGS+=(--write-redacted-json "$CLAIM_JSON")
fi
"${ARGS[@]}"
echo "OK reviewer packet ready: $OUT_DIR"
