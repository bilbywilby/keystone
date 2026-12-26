#!/bin/sh
set -eu
umask 077

REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$REPO_ROOT"

fail=0
checked=0
skipped=0
TMPDIR="${TMPDIR:-/tmp}"
out="$TMPDIR/keystone_validate_one.json"
err="$TMPDIR/keystone_validate_one.err"
trap 'rm -f "$out" "$err"' EXIT INT TERM

for f in Health/fixtures/claim_fixtures_*.json Health/fixtures/claim_fixtures.json; do
  [ -f "$f" ] || continue
  checked=$((checked + 1))
  if python3 Health/src/validate_audit_json.py --json "$f" >"$out" 2>"$err"; then
    echo "OK  $f"
  else
    # raw claim fixture is expected to be non-audit shape
    if grep -q "SHAPE_UNSUPPORTED" "$out" "$err" 2>/dev/null; then
      echo "SKIP(raw) $f"
      skipped=$((skipped + 1))
    else
      echo "FAIL $f"
      cat "$err" 2>/dev/null || true
      cat "$out" 2>/dev/null || true
      fail=1
    fi
  fi
done

rm -f "$out" "$err"

echo "checked=$checked skipped_raw=$skipped"
if [ "$fail" -ne 0 ]; then
  exit 1
fi
