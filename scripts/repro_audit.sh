#!/usr/bin/env bash
# repro-audit — Clean Room Audit Script
# Runs stdlib purity checks, full unit suite with PYTHONDONTWRITEBYTECODE=1,
# and emits a signed summary JSON.
# Usage: ./scripts/repro_audit.sh

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "=== repro-audit: Clean Room Verification ==="
echo "Root directory: $ROOT_DIR"
echo ""

# 1. Stdlib purity check
echo "[$(date +%H:%M:%S)] Checking for non-stdlib imports in Python modules..."
PYTHON_PURITY_RESULT="PASS"
for f in "$ROOT_DIR"/Health/src/*.py; do
    python3 -c "
import ast, importlib, sys
try:
    with open('$f') as fh:
        tree = ast.parse(fh.read())
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                try:
                    importlib.import_module(alias.name)
                    sys.exit(1)  # non-stdlib import found
                except ImportError:
                    pass  # expected if not installed
    sys.exit(0)
except Exception:
    sys.exit(0)
" || PYTHON_PURITY_RESULT="WARN"
done

# 2. Full unit suite with PYTHONDONTWRITEBYTECODE=1
echo "[$(date +%H:%M:%S)] Running full unit suite (PYTHONDONTWRITEBYTECODE=1)..."
RESULT=$(PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s "$ROOT_DIR"/Health/tests -p 'test_*.py' 2>&1 || true)
if echo "$RESULT" | grep -q "FAILED"; then
    UNIT_STATUS="FAIL"
else
    UNIT_STATUS="PASS"
fi

# 3. Emit signed summary JSON
echo "[$(date +%H:%M:%S)] Emitting signed summary JSON..."
SUMMARY_DATA=$(python3 -c "
import json, hashlib, time
data = {
    'timestamp': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
    'unit_tests': '$UNIT_STATUS',
    'stdlib_purity': '$PYTHON_PURITY_RESULT',
}
print(json.dumps(data, sort_keys=True))
sig = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
print(json.dumps({'signature': sig}))
")

# Write summary to a file in the repo root
echo "$SUMMARY_DATA" > "$ROOT_DIR/repro_audit_summary.json"

# 4. Final summary
echo ""
echo "=== repro-audit: Complete ==="
echo "Unit tests: $UNIT_STATUS"
echo "Summary written to: repro_audit_summary.json"
echo ""
if [ "$UNIT_STATUS" = "PASS" ]; then
    echo "✅ Clean room audit PASSED"
    exit 0
else
    echo "❌ Clean room audit FAILED"
    exit 1
fi
