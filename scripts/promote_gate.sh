#!/bin/sh
set -eu
umask 077

# Purpose: Fail-closed promotion gate (manifest + optional attestation + PII scan).
# Example: sh scripts/promote_gate.sh --scan-staged
# Example: sh scripts/promote_gate.sh --signature dist/bundle.sig --public-key-hex-file keys/release.pub.hex --scan-path dist/

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
cd "$ROOT"

exec python3 tools/kh_tools/kh_ctl.py promote-check --root . --manifest MANIFEST.sha256 "$@"
