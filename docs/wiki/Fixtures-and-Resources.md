# Fixtures and Resources

## Fixtures (`Health/fixtures/`)
Example claim files used for tests and practice. Includes raw claim fixtures and audit-output fixtures.

Verify:
```sh
python3 Health/src/fixtures_manifest_tool.py verify --json
```

## Resources (`Health/resources/`)
Reference data (not legal advice):
- PA/federal references
- CPT/modifier, POS, CARC/RARC, NCCI PTP examples
- denial scenarios and rules
- appeal checklist and case intake template
- plain-English common words
- project profile/status

All JSON resources are checked by `Health/tests/test_resources_integrity.py`.
