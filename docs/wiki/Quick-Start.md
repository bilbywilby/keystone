# Quick Start

## Requirements
- Python 3 (stdlib only)
- Termux/POSIX shell (or any terminal)

## Check the project
```sh
sh scripts/peepaw_meemaw_check.sh
```

## Check an audit JSON file
```sh
python3 Health/src/validate_audit_json.py --json Health/fixtures/claim_fixtures_nsa_oon.json
python3 Health/src/plain_english_summary.py Health/fixtures/claim_fixtures_nsa_oon.json
```

## Run all checks (developer/operator)
```sh
sh scripts/run_all_checks.sh
```

## Refresh integrity ledger after tracked gate changes
```sh
sh scripts/refresh_manifest.sh
```
