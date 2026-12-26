# ==============================================================================
# Health/verify_implementation.py
# Lightweight implementation smoke-check script
# ------------------------------------------------------------------------------
# Purpose:
#   Quick local smoke check for core implementation artifacts (schema, validator,
#   key modules) without running the full unittest suite.
#
# Use when:
#   - doing a fast sanity check after edits
#   - confirming imports/entry points resolve in the current environment
#
# Run:
#   python3 Health/verify_implementation.py
#
# Note:
#   This is a convenience script; authoritative verification is the unittest suite:
#   cd "Keystone Health" && PYTHONPATH="Health:Health/src" python3 -m unittest discover -s Health/tests -p "test_*.py"
# ==============================================================================
#!/usr/bin/env python3
"""Quick verification script for schema and audit engine."""
import sys
import os

# Add the project to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'Keystone Health', 'Health'))

from src.schema import ClaimRecord, load_benchmark
from src.audit_engine import AuditEngine, load_benchmark as load_eng_benchmark

# Test 1: Create claim from raw JSON
print('=== Test 1: Create claim from raw JSON ===')
raw = {
    'record_id': 'TEST-001',
    'policy_id': 'POL-001',
    'service_date': '2023-06-20',
    'billed_amount': 12500,
    'allowed_amount': 8500,
    'paid_amount': 2100,
    'denial_reason': 'out-of-network benefit not available'
}
record = ClaimRecord.from_raw_json(raw)
print(f'Record created: {record.record_id}')
print(f'ssn_token: {record._ssn_token[:16]}...' if record._ssn_token else 'ssn_token: (empty)')
print(f'dob_token: {record._dob_token[:16]}...' if record._dob_token else 'dob_token: (empty)')
print(f'to_json output length: {len(record.to_json())}')

# Test 2: Run audit engine
print()
print('=== Test 2: Run audit engine ===')
benchmark = load_eng_benchmark()
engine = AuditEngine(benchmark)
report = engine.audit(record)
print(f'Violations count: {report.flagged_count()}')
print(f'High severity: {report.high_severity_count()}')
print(f'Summary: {report.summary}')

# Test 3: Print violations if any
if report.violations:
    print()
    print('Violations:')
    for v in report.violations:
        print(f'  - {v.rule_name} ({v.severity}): {v.message}')

# Test 4: Check the fixtures
print()
print('=== Test 3: Load fixtures ===')
import json
from pathlib import Path
fixtures_path = Path('fixtures/claim_fixtures.json')
with open(fixtures_path) as f:
    fixtures = json.load(f)
print(f'Loaded {len(fixtures)} fixtures')
for fixt in fixtures:
    r = ClaimRecord.from_raw_json(fixt)
    print(f'  {r.record_id}: service_date={r.service_date}, billed={r.billed_amount}, allowed={r.allowed_amount}, paid={r.paid_amount}')

print()
print('All tests passed!')