#!/usr/bin/env sh
set -eu
umask 077

# Purpose: Smoke-test branch detection logic in a staged sync_wiki.sh script.
# Use case: Maintainer verification of wiki sync script behavior.
# Example: sh scripts/test_branch_detection.sh /tmp/keystone-sync/sync_wiki.sh
SCRIPT_PATH="${1:-${TMPDIR:-/tmp}/keystone-sync/sync_wiki.sh}"
[ -f "$SCRIPT_PATH" ] || { printf 'Missing sync_wiki.sh at %s\n' "$SCRIPT_PATH" >&2; exit 2; }

WORK="$(mktemp -d "${TMPDIR:-/tmp}/wiki-branch-test.XXXXXX")"
trap 'rm -rf "$WORK"' EXIT HUP INT TERM

FAILURES=0
pass() { printf 'PASS: %s\n' "$1"; }
fail() { printf 'FAIL: %s\n' "$1" >&2; FAILURES=$((FAILURES + 1)); }

make_repo_fixture() {
  repo_dir="$1"
  mkdir -p "${repo_dir}/docs/wiki"
  cat << 'MD' > "${repo_dir}/docs/wiki/Home.md"
# Home

See [Quick Start](Quick-Start.md#overview).
MD
  cat << 'MD' > "${repo_dir}/docs/wiki/Quick-Start.md"
# Quick Start

## Overview

Local test fixture.
MD
}

seed_bare_with_branch() {
  bare_dir="$1"
  branch="$2"
  seed_dir="${WORK}/seed_$$_${branch}"
  rm -rf "$seed_dir"

  git init --bare -b "$branch" "$bare_dir" >/dev/null 2>&1 || {
    git init --bare "$bare_dir" >/dev/null 2>&1
    git -C "$bare_dir" symbolic-ref HEAD "refs/heads/${branch}"
  }

  git clone "$bare_dir" "$seed_dir" >/dev/null 2>&1
  git -C "$seed_dir" config user.name "test"
  git -C "$seed_dir" config user.email "test@example.invalid"
  git -C "$seed_dir" checkout -B "$branch" >/dev/null 2>&1
  printf '# Home\n' > "${seed_dir}/Home.md"
  git -C "$seed_dir" add Home.md
  git -C "$seed_dir" commit -m "init" >/dev/null 2>&1
  git -C "$seed_dir" push -u origin "refs/heads/${branch}" >/dev/null 2>&1
  git -C "$bare_dir" symbolic-ref HEAD "refs/heads/${branch}"
}

REPO_FIXTURE="${WORK}/repo"
make_repo_fixture "$REPO_FIXTURE"

# 1. Symref detection (custom default branch e.g. wiki-main)
BARE_SYMREF="${WORK}/bare_symref.git"
seed_bare_with_branch "$BARE_SYMREF" "wiki-main"
OUT_SYMREF="${WORK}/out_symref.log"
if sh "$SCRIPT_PATH" --dry-run --repo "$REPO_FIXTURE" --remote "$BARE_SYMREF" >"$OUT_SYMREF" 2>&1 \
  && grep -q 'target branch: wiki-main' "$OUT_SYMREF"; then
  pass "symref detection resolves custom default branch wiki-main"
else
  fail "symref detection failed"
  cat "$OUT_SYMREF" >&2 || true
fi

# 2. Ambiguous multi-branch remote without symref HEAD must fail
BARE_AMB="${WORK}/bare_amb.git"
seed_bare_with_branch "$BARE_AMB" "release-a"
SEED_B="${WORK}/seed_b"
git clone "$BARE_AMB" "$SEED_B" >/dev/null 2>&1
git -C "$SEED_B" config user.name "test"
git -C "$SEED_B" config user.email "test@example.invalid"
git -C "$SEED_B" checkout -b "release-b" >/dev/null 2>&1
git -C "$SEED_B" push -u origin "refs/heads/release-b" >/dev/null 2>&1
rm -f "${BARE_AMB}/HEAD"
printf 'ref: refs/heads/nonexistent\n' > "${BARE_AMB}/HEAD"

OUT_AMB="${WORK}/out_amb.log"
set +e
sh "$SCRIPT_PATH" --dry-run --repo "$REPO_FIXTURE" --remote "$BARE_AMB" >"$OUT_AMB" 2>&1
RC_AMB=$?
set -e
if [ "$RC_AMB" -ne 0 ] && grep -q 'Unable to safely determine target branch' "$OUT_AMB"; then
  pass "ambiguous multi-branch remote without valid HEAD is rejected"
else
  fail "ambiguous remote should have failed (rc=${RC_AMB})"
  cat "$OUT_AMB" >&2 || true
fi

# 3. Empty remote: rejected by default, allowed with --allow-create-branch
BARE_EMPTY="${WORK}/bare_empty.git"
git init --bare "$BARE_EMPTY" >/dev/null 2>&1

OUT_EMPTY_DENY="${WORK}/out_empty_deny.log"
set +e
sh "$SCRIPT_PATH" --dry-run --repo "$REPO_FIXTURE" --remote "$BARE_EMPTY" >"$OUT_EMPTY_DENY" 2>&1
RC_EMPTY_DENY=$?
set -e
if [ "$RC_EMPTY_DENY" -ne 0 ]; then
  pass "empty bare remote rejected without --allow-create-branch"
else
  fail "empty bare remote unexpectedly succeeded without --allow-create-branch"
fi

OUT_EMPTY_ALLOW="${WORK}/out_empty_allow.log"
if sh "$SCRIPT_PATH" --dry-run --allow-create-branch --repo "$REPO_FIXTURE" --remote "$BARE_EMPTY" >"$OUT_EMPTY_ALLOW" 2>&1 \
  && grep -q 'target branch: master' "$OUT_EMPTY_ALLOW"; then
  pass "empty bare remote allowed with --allow-create-branch (--dry-run)"
else
  fail "empty bare remote failed with --allow-create-branch"
  cat "$OUT_EMPTY_ALLOW" >&2 || true
fi

# 4. Live push to empty bare remote with --allow-create-branch + --branch
BARE_PUSH="${WORK}/bare_push.git"
git init --bare "$BARE_PUSH" >/dev/null 2>&1
OUT_PUSH="${WORK}/out_push.log"
if sh "$SCRIPT_PATH" --allow-create-branch --branch "wiki-init" --repo "$REPO_FIXTURE" --remote "$BARE_PUSH" >"$OUT_PUSH" 2>&1 \
  && git --git-dir="$BARE_PUSH" show-ref --verify --quiet "refs/heads/wiki-init"; then
  pass "live push initializes requested branch on empty bare remote"
else
  fail "live push to empty bare remote failed"
  cat "$OUT_PUSH" >&2 || true
fi

if [ "$FAILURES" -ne 0 ]; then
  printf '%d test(s) failed.\n' "$FAILURES" >&2
  exit 1
fi

printf 'All branch detection tests passed.\n'
