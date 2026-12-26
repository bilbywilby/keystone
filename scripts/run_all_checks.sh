#!/bin/sh
set -eu
umask 077

REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$REPO_ROOT"

echo "== manifest verify =="
python3 Health/src/fixtures_manifest_tool.py verify --json

echo "== gate =="
sh scripts/verify_manifest_gate.sh

echo "== full test suite =="
PYTHONPATH="Health:Health/src" python3 -m unittest discover -s Health/tests -p "test_*.py" -v

echo "== manifest/leak guard =="
python3 -m unittest test_manifest_and_leak_guard -v

echo "== wiki validation =="
sh scripts/verify_wiki.sh

echo "ALL CHECKS PASSED"
