#!/usr/bin/env bash
set -euo pipefail
umask 077

BUNDLE_PATH="${1:-}"
EXPECTED_SHA="${2:-}"

if [ -z "$BUNDLE_PATH" ] || [ -L "$BUNDLE_PATH" ] || [ ! -f "$BUNDLE_PATH" ]; then
  echo "Usage: verify_keystone_bundle.sh <bundle_path> [expected_head_sha]" >&2
  exit 2
fi

BUNDLE_ABS="$(cd "$(dirname "$BUNDLE_PATH")" && pwd -P)/$(basename "$BUNDLE_PATH")"
OUT_DIR="$(dirname "$BUNDLE_ABS")"
MANIFEST_PATH="${OUT_DIR}/MANIFEST.sha256"
SIDECAR_PATH="${BUNDLE_ABS}.sha256"

if [ ! -f "$MANIFEST_PATH" ] || [ -L "$MANIFEST_PATH" ]; then
  echo "Missing or symlinked MANIFEST.sha256: $MANIFEST_PATH" >&2
  exit 1
fi

BASE_TMP="${TMPDIR:-/data/data/com.termux/files/usr/tmp}"
[ -d "$BASE_TMP" ] || BASE_TMP="/tmp"
VERIFY_DIR="$(mktemp -d "${BASE_TMP}/keystone_verify.XXXXXX")"
trap 'rm -rf "$VERIFY_DIR"' EXIT

# 1. Validate checksums before touching Git objects.
(
  cd "$OUT_DIR"
  LC_ALL=C sha256sum -c MANIFEST.sha256 --status
  if [ -f "$SIDECAR_PATH" ] && [ ! -L "$SIDECAR_PATH" ]; then
    sha256sum -c "$(basename "$SIDECAR_PATH")" --status
  fi
)

# 2. Verify bundle integrity and clone into an isolated scratch checkout.
git init --quiet --bare "$VERIFY_DIR/bare"
git -C "$VERIFY_DIR/bare" bundle verify "$BUNDLE_ABS" >/dev/null 2>&1
CLONE_DIR="${VERIFY_DIR}/repo"
git clone --quiet "$BUNDLE_ABS" "$CLONE_DIR"

ACTUAL_SHA="$(git -C "$CLONE_DIR" rev-parse HEAD)"
git -C "$CLONE_DIR" fsck --strict --no-dangling >/dev/null 2>&1

if [ -n "$EXPECTED_SHA" ]; then
  EXPECTED_NORM="$(printf '%s' "$EXPECTED_SHA" | tr '[:upper:]' '[:lower:]')"
  ACTUAL_NORM="$(printf '%s' "$ACTUAL_SHA" | tr '[:upper:]' '[:lower:]')"
  case "$ACTUAL_NORM" in
    "${EXPECTED_NORM}"*) ;;
    *)
      echo "HEAD mismatch: expected ${EXPECTED_SHA}, got ${ACTUAL_SHA}" >&2
      exit 1
      ;;
  esac
fi

printf 'verified=ok\nbundle=%s\nhead=%s\nmanifest=%s\n' \
  "$BUNDLE_ABS" "$ACTUAL_SHA" "$MANIFEST_PATH"
