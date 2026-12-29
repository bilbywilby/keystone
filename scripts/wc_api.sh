#!/usr/bin/env sh
set -eu
umask 077

# Purpose: Stable CLI wrapper for Keystone wildcard JSON API.
# Use case: Termux/CI/Chaquopy callers dispatch wc actions with consistent PYTHONPATH.
# Example: echo '{"value":"12.34"}' | sh scripts/wc_api.sh --action to_cents
REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$REPO_ROOT"
PYTHONPATH="${REPO_ROOT}:${REPO_ROOT}/Health/src${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONPATH
export PYTHONDONTWRITEBYTECODE=1
exec python3 -m wildcards.wc_api "$@"
