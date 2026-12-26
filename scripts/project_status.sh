#!/bin/sh
set -eu
umask 077

# Purpose: Print a quick, evidence-friendly project status snapshot (read-only).
# Use case: Maintainer/agent handoff before changes.
# Example: sh scripts/project_status.sh

REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$REPO_ROOT"

echo "== Keystone Health status =="
echo "head: $(git rev-parse --short HEAD 2>/dev/null || echo unknown)"
echo "branch: $(git branch --show-current 2>/dev/null || echo unknown)"
echo "dirty: $(if [ -n "$(git status --short 2>/dev/null)" ]; then echo yes; else echo no; fi)"
echo "remote: $(git remote get-url origin 2>/dev/null || echo none)"
echo
echo "== recent commits =="
git --no-pager log --oneline -5 2>/dev/null || true
echo
echo "== key files =="
for f in README.md START_HERE.md PROJECT_GUIDE.md docs/PROJECT_ARCHITECTURE_STATUS.md Health/src/unknowns_ledger.py Health/src/idr_compiler.py scripts/fold_all_in.sh scripts/run_all_checks.sh; do
  if [ -f "$f" ]; then echo "ok  $f"; else echo "miss $f"; fi
done
echo
echo "== quick test hint =="
echo "PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=\"Health:Health/src\" python3 -m unittest discover -s Health/tests -p \"test_*.py\""
