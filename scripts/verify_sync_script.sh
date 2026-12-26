#!/usr/bin/env sh
set -eu
umask 077

# Purpose: Verify a staged sync_wiki.sh copy matches expected behavior/metadata.
# Use case: Maintainer safety check before using staged wiki sync script.
# Example: sh scripts/verify_sync_script.sh --repo . --staged /tmp/keystone-sync/sync_wiki.sh
REPO_ROOT="${PWD}"
STAGED_SCRIPT="${TMPDIR:-/tmp}/keystone-sync/sync_wiki.sh"
CHECK_INDEX=1

while [ "$#" -gt 0 ]; do
  case "$1" in
    --repo) shift; REPO_ROOT="$1" ;;
    --staged) shift; STAGED_SCRIPT="$1" ;;
    --no-index) CHECK_INDEX=0 ;;
    *) printf 'Unknown option: %s\n' "$1" >&2; exit 2 ;;
  esac
  shift
done

TARGET="${REPO_ROOT}/scripts/sync_wiki.sh"
[ -f "$TARGET" ] || { printf 'Missing %s\n' "$TARGET" >&2; exit 1; }
[ ! -L "$TARGET" ] || { printf 'Refusing symlink at %s\n' "$TARGET" >&2; exit 1; }
[ -x "$TARGET" ] || { printf 'Missing executable bit on %s\n' "$TARGET" >&2; exit 1; }

[ -f "$STAGED_SCRIPT" ] || { printf 'Missing staged script %s\n' "$STAGED_SCRIPT" >&2; exit 1; }
[ ! -L "$STAGED_SCRIPT" ] || { printf 'Refusing symlink at %s\n' "$STAGED_SCRIPT" >&2; exit 1; }

if ! cmp -s "$STAGED_SCRIPT" "$TARGET"; then
  printf 'Mismatch between staged %s and %s\n' "$STAGED_SCRIPT" "$TARGET" >&2
  diff -u "$STAGED_SCRIPT" "$TARGET" >&2 || true
  exit 1
fi

if [ "$CHECK_INDEX" -eq 1 ] && git -C "$REPO_ROOT" rev-parse --git-dir >/dev/null 2>&1; then
  MODE="$(git -C "$REPO_ROOT" ls-files --stage -- scripts/sync_wiki.sh | awk '{print $1; exit}')"
  if [ -z "$MODE" ]; then
    printf 'scripts/sync_wiki.sh is not tracked in Git index\n' >&2
    exit 1
  fi
  if [ "$MODE" != "100755" ]; then
    printf 'Expected Git index mode 100755 for scripts/sync_wiki.sh, got %s\n' "$MODE" >&2
    exit 1
  fi
  INDEX_BLOB="$(git -C "$REPO_ROOT" rev-parse :scripts/sync_wiki.sh)"
  WORK_BLOB="$(git -C "$REPO_ROOT" hash-object scripts/sync_wiki.sh)"
  if [ "$INDEX_BLOB" != "$WORK_BLOB" ]; then
    printf 'Working tree scripts/sync_wiki.sh differs from staged Git index\n' >&2
    exit 1
  fi
fi

printf 'Verified %s matches %s and is executable.\n' "$TARGET" "$STAGED_SCRIPT"
