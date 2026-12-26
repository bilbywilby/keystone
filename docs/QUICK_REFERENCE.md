# Quick Reference (One Page)

<!--
Purpose: One-page cheat sheet for common Keystone Health commands.
Safety: No PHI. No medical/legal/coverage advice. Offline/local only.
-->

## Peepaw/Meemaw (easy)
```sh
sh scripts/peepaw_meemaw_check.sh
sh scripts/check_my_file.sh YOUR_FILE.json
sh scripts/make_report.sh YOUR_FILE.json
sh scripts/open_app.sh
```

## Real-world files
- Missing-info denial: `Health/fixtures/claim_fixtures_missing_info_denial.json`
- Prior auth denial: `Health/fixtures/claim_fixtures_prior_auth_denial.json`
- Medicare COB secondary: `Health/fixtures/claim_fixtures_medicare_cob_secondary.json`
- Emergency/NSA: `Health/fixtures/claim_fixtures_nsa_emergency.json`

## Maintainer
```sh
PYTHONDONTWRITEBYTECODE=1 sh scripts/run_all_checks.sh
sh scripts/validate_all_fixtures.sh
python3 Health/src/fixtures_manifest_tool.py verify --json
```

## Exit codes (common)
| Code | Meaning | What to do |
|---|---|---|
| 0 | OK / pass | Continue |
| 1 | Gate/validation failed (report may be written) | Read the report/errors; fix data/process |
| 2 | Integrity/input/usage error (fail closed) | Fix path/JSON/manifest/tamper; do not trust output |

## Safety rules
- Use de-identified data only (no SSN/full DOB/member ID/address).
- Money in JSON is integer cents (`*_cents`).
- Treat FAIL as “stop and fix input/integrity”.
