#!/bin/sh
set -eu
umask 077
REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$REPO_ROOT"
sh scripts/sync_wiki.sh --validate-only --repo "$REPO_ROOT"
