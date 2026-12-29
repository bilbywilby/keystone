#!/usr/bin/env sh
set -eu
umask 077

# Purpose: Run wildcard golden replay + scaffold tests (stdlib-only).
# Use case: Quick local/CI check for wc01-wc10 + M3 wildcard modules.
# Example: sh scripts/wc_replay_check.sh
REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$REPO_ROOT"
PYTHONPATH="${REPO_ROOT}:${REPO_ROOT}/Health/src${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONPATH
python3 -m unittest wildcards.tests.test_wc_scaffold wildcards.tests.test_wc_api wildcards.tests.test_m3_wildcards wildcards.tests.test_new_10_wildcards -v
