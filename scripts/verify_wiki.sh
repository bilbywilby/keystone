#!/bin/sh
set -eu
umask 077

# Purpose: Validate wiki source/docs (read-only).
# Use case: Maintainer preflight before syncing wiki.
# Example: sh scripts/verify_wiki.sh
REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$REPO_ROOT"
sh scripts/sync_wiki.sh --validate-only --repo "$REPO_ROOT"
python3 scripts/check_wiki_links.py
