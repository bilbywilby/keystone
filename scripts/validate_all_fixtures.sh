#!/bin/sh
set -eu
umask 077

# Purpose: Validate all fixture JSON files (audit-output + raw claim input).
# Use case: Maintainer check before commit/CI.
# Example: sh scripts/validate_all_fixtures.sh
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
    # raw claim fixture is expected to be non-audit shape; validate with raw schema logic
    if grep -q "SHAPE_UNSUPPORTED" "$out" "$err" 2>/dev/null; then
      if python3 - "$f" <<'PY' >"$out" 2>"$err"
import json, sys
from pathlib import Path
p = Path(sys.argv[1])
data = json.loads(p.read_text(encoding='utf-8'))
required = {"record_id","policy_id","service_date","billed_amount","allowed_amount","paid_amount","denial_reason","rules_version","audit_run_id"}
if not isinstance(data, list) or not data:
    raise SystemExit('root must be non-empty array')
for i,item in enumerate(data):
    if not isinstance(item, dict):
        raise SystemExit(f'root[{i}] not object')
    missing = sorted(required - set(item.keys()))
    extra = sorted(set(item.keys()) - required)
    if missing or extra:
        raise SystemExit(f'root[{i}] key mismatch missing={missing} extra={extra}')
    for k in ('billed_amount','allowed_amount','paid_amount'):
        v=item[k]
        if isinstance(v,bool) or not isinstance(v,int) or v < 0:
            raise SystemExit(f'root[{i}].{k} invalid')
    dr=item['denial_reason']
    if not (isinstance(dr,str) or dr is None):
        raise SystemExit(f'root[{i}].denial_reason invalid')
print('ok')
PY
      then
        echo "OK(raw) $f"
      else
        echo "FAIL(raw) $f"
        cat "$err" 2>/dev/null || true
        cat "$out" 2>/dev/null || true
        fail=1
      fi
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
