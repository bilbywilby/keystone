#!/bin/sh
set -eu
umask 077

REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$REPO_ROOT"

echo "== manifest/leak guard =="
python3 -m unittest test_manifest_and_leak_guard -v
