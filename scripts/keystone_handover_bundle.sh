#!/usr/bin/env bash
set -euo pipefail
umask 077

usage() {
  cat <<'EOF' >&2
Usage: keystone_handover_bundle.sh --repo-root <path> --out-dir <path> [--ref <rev>] [--allow-dirty]

Creates an out-of-tree Git bundle, a deterministic SHA-256 manifest (LC_ALL=C sorted),
and a sidecar checksum file, then verifies both before exiting.
EOF
}

REPO_ROOT=""
OUT_DIR=""
TARGET_REF="HEAD"
ALLOW_DIRTY=0

while [ "$#" -gt 0 ]; do
  case "$1" in
    --repo-root)
      REPO_ROOT="${2:-}"
      shift 2
      ;;
    --out-dir)
      OUT_DIR="${2:-}"
      shift 2
      ;;
    --ref)
      TARGET_REF="${2:-}"
      shift 2
      ;;
    --allow-dirty)
      ALLOW_DIRTY=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      usage
      exit 2
      ;;
  esac
done

if [ -z "$REPO_ROOT" ] || [ -z "$OUT_DIR" ]; then
  usage
  exit 2
fi

if [ -L "$REPO_ROOT" ] || [ ! -d "$REPO_ROOT" ]; then
  echo "Invalid or symlinked repo root: $REPO_ROOT" >&2
  exit 1
fi

if [ -L "$OUT_DIR" ]; then
  echo "Refusing symlinked output dir: $OUT_DIR" >&2
  exit 1
fi

REPO_ABS="$(cd "$REPO_ROOT" && pwd -P)"
if ! git -C "$REPO_ABS" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "Not a Git work tree: $REPO_ABS" >&2
  exit 1
fi

if [ "$ALLOW_DIRTY" -eq 0 ] && [ -n "$(git -C "$REPO_ABS" status --porcelain)" ]; then
  echo "Working tree has uncommitted changes; pass --allow-dirty to bundle anyway." >&2
  exit 1
fi

BASE_TMP="${TMPDIR:-/data/data/com.termux/files/usr/tmp}"
if [ ! -d "$BASE_TMP" ]; then
  BASE_TMP="/tmp"
fi

STAGING_DIR="$(mktemp -d "${BASE_TMP}/keystone_handover.XXXXXX")"
cleanup() {
  rm -rf "$STAGING_DIR"
}
trap cleanup EXIT

mkdir -p "$OUT_DIR"
chmod 0700 "$OUT_DIR"
OUT_ABS="$(cd "$OUT_DIR" && pwd -P)"

case "$OUT_ABS/" in
  "$REPO_ABS/"*)
    echo "Refusing in-tree output directory: $OUT_ABS" >&2
    exit 1
    ;;
esac

REPO_NAME="$(basename "$REPO_ABS" | tr -c 'A-Za-z0-9._-' '_')"
SHORT_SHA="$(git -C "$REPO_ABS" rev-parse --short=12 "$TARGET_REF")"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
BUNDLE_NAME="${REPO_NAME}-${SHORT_SHA}-${STAMP}.bundle"

STAGED_BUNDLE="${STAGING_DIR}/${BUNDLE_NAME}"
STAGED_MANIFEST="${STAGING_DIR}/MANIFEST.sha256"
STAGED_SIDECAR="${STAGING_DIR}/${BUNDLE_NAME}.sha256"

# 1. Create bundle in scratch space and verify Git object integrity.
git -C "$REPO_ABS" bundle create "$STAGED_BUNDLE" "$TARGET_REF"
git -C "$REPO_ABS" bundle verify "$STAGED_BUNDLE" >/dev/null 2>&1

# 2. Generate deterministic SHA-256 manifest for staged handover artifacts.
(
  cd "$STAGING_DIR"
  LC_ALL=C find . -maxdepth 1 -type f ! -name 'MANIFEST.sha256' \
    | sed 's|^\./||' \
    | LC_ALL=C sort \
    | xargs -r sha256sum
) > "$STAGED_MANIFEST"

(
  cd "$STAGING_DIR"
  sha256sum "$BUNDLE_NAME" > "${BUNDLE_NAME}.sha256"
)
chmod 0600 "$STAGED_BUNDLE" "$STAGED_MANIFEST" "$STAGED_SIDECAR"

# 3. Verify staged manifest before atomic promotion.
(
  cd "$STAGING_DIR"
  LC_ALL=C sha256sum -c MANIFEST.sha256 --status
)

FINAL_BUNDLE="${OUT_ABS}/${BUNDLE_NAME}"
FINAL_MANIFEST="${OUT_ABS}/MANIFEST.sha256"
FINAL_SIDECAR="${OUT_ABS}/${BUNDLE_NAME}.sha256"

if [ -L "$FINAL_BUNDLE" ] || [ -L "$FINAL_MANIFEST" ] || [ -L "$FINAL_SIDECAR" ]; then
  echo "Refusing to overwrite symlinked destination artifact." >&2
  exit 1
fi

mv -f "$STAGED_BUNDLE" "$FINAL_BUNDLE"
mv -f "$STAGED_MANIFEST" "$FINAL_MANIFEST"
mv -f "$STAGED_SIDECAR" "$FINAL_SIDECAR"
chmod 0600 "$FINAL_BUNDLE" "$FINAL_MANIFEST" "$FINAL_SIDECAR"

# 4. Final verification from destination directory.
(
  cd "$OUT_ABS"
  sha256sum -c "${BUNDLE_NAME}.sha256" --status
)
git -C "$REPO_ABS" bundle verify "$FINAL_BUNDLE" >/dev/null 2>&1

printf 'bundle=%s\nmanifest=%s\nsidecar=%s\n' \
  "$FINAL_BUNDLE" "$FINAL_MANIFEST" "$FINAL_SIDECAR"
