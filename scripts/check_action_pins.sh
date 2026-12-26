#!/bin/sh
set -eu
umask 077

# Purpose: Verify GitHub Actions `uses:` refs are pinned to full SHAs.
# Use case: CI/supply-chain hygiene check.
# Example: sh scripts/check_action_pins.sh
# Note: --resolve-tags requires network (git ls-remote).

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT"

fail=0
for f in .github/workflows/*.yml .github/workflows/*.yaml; do
  [ -f "$f" ] || continue
  while IFS= read -r line || [ -n "$line" ]; do
    ref=$(printf '%s\n' "$line" | sed -n 's/^[[:space:]]*-\{0,1\}[[:space:]]*uses:[[:space:]]*\([^[:space:]#][^[:space:]#]*\).*/\1/p')
    [ -n "$ref" ] || continue
    case "$ref" in ./*|docker://*) continue ;; esac
    case "$ref" in *@*) ;; *) echo "FAIL $f: missing @ in $ref"; fail=1; continue ;; esac
    ver=${ref##*@}
    echo "$ver" | grep -Eq '^[0-9a-f]{40}$' || { echo "FAIL $f: not SHA pinned: $ref"; fail=1; continue; }
    echo "OK $f $ref"
  done < "$f"
done

if [ "$fail" -ne 0 ]; then
  exit 1
fi

echo "All workflow actions are SHA-pinned."
