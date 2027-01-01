# Keystone Health Forensic Audit Engine

Zero-dependency Python (stdlib-only) toolkit for forensic medical-claim audit workflows: schema validation, statutory-rule checks, appeal/IDR packet rendering, deterministic fixture manifests, and CI integrity gates.

## What this repo contains
- `Health/src/` — audit engine, schema/validator, CLI driver, appeal/IDR packet renderer + atomic IO, validation summary, fixture manifest tool.
- `Health/tests/` — unittest contract suites (schema, fixtures, determinism, manifest/guard, CLI).
- `Health/fixtures/` — JSON claim fixtures + `fixtures_manifest.json` (sha256/byte-length ledger).
- `Health/resources/` — reference data (codes/rules/resources used by audit scenarios).
- `Health/docs/` — CLI/contract notes.
- `scripts/` — verification gate scripts.
- `.github/workflows/` — read-only CI gate.

## Current status (2027-01-01)
- **Canonical repo:** `bilbywilby/keystone` (`master`). Handover snapshot: [`HANDOVER.json`](HANDOVER.json).
- **Focus:** Keystone Health 2027 roadmap — ship the on-device core loop **bill → flag → letter** (no account) before 2027-11-01; freeze add-on scope until that loop works.
- **CI:** 2027-01-01 fixes landed for the prior red gates (outlier small-sample guard, portable autopilot lock path, manifest refresh, wildcards gate fixture-mode chmod on checkout). Verify live status with `gh run list --repo bilbywilby/keystone --limit 6`.
- **Known open issues:** Hosted UI CSP smoke fails when triggered (`.onclick=` in `dist/hosted/assets/triage.*.js`); public rate tables still need PID-approved 2027 rates (not requested rates). See `HANDOVER.json`.

## Architecture / status
- Full architecture + mermaid + GitHub tracking: [`docs/PROJECT_ARCHITECTURE_STATUS.md`](docs/PROJECT_ARCHITECTURE_STATUS.md)
- Upgrade/review manifest (all scripts + key files): [`docs/UPGRADE_MANIFEST.md`](docs/UPGRADE_MANIFEST.md)
- Quick status: `sh scripts/project_status.sh`

## Quick start
```sh
# one-command maintainer fold-in (checks + tests + wiki validation)
sh scripts/fold_all_in.sh

# verify fixture manifest (read-only)
python3 Health/src/fixtures_manifest_tool.py verify --json

# run manifest/validation gate (Termux/POSIX)
sh scripts/verify_manifest_gate.sh

# run Health test suite
PYTHONPATH="Health:Health/src" python3 -m unittest discover -s Health/tests -p "test_*.py" -v

# run root + wildcards suites (same as CI gates)
python3 -m unittest discover -s tests -p 'test_*.py'
python3 -m unittest discover -s wildcards/tests -p 'test_*.py'

# run manifest/leak guard
python3 -m unittest test_manifest_and_leak_guard -v
```

## CLI (appeal packet)
```sh
cd Health
python3 -m src.cli_driver appeal-packet fixtures/claim_fixtures.json -o /tmp/out.md --error-summary
```
- JSON receipt -> stdout
- human validation summary -> stderr (`--error-summary`)

## Integrity model
- Integer cents (`*_cents`) for money (no float money).
- Deterministic fixture manifest (`sha256_raw_utf8`, `byte_length`) with atomic writes.
- `MANIFEST.sha256` ledger + `test_manifest_and_leak_guard.py`.
- Pre-commit hook: `.git/hooks/pre-commit` (or tracked `scripts/hooks/pre-commit`).
- CI: read-only manifest/guard gate + full `Health/tests` suite (`.github/workflows/fixtures_manifest_gate.yml`).

## Real-world use cases (copy/paste)
See **[`docs/USE_CASES.md`](docs/USE_CASES.md)** for step-by-step examples, **[`docs/QUICK_REFERENCE.md`](docs/QUICK_REFERENCE.md)** for a one-page cheat sheet, and **[`docs/FILE_GUIDE.md`](docs/FILE_GUIDE.md)** for a file/path map:
- denied for missing info (CO-16), prior auth denial, Medicare COB secondary, emergency/NSA
- make a case folder + printable report
- offline browser app (no internet)
- maintainer MPFS/GPCI/NCCI pack diff

## Real-world resources
See `Health/resources/` for PA/NSA/501(r)/FDCPA references, CPT/modifier and CARC/RARC examples, NCCI PTP examples, denial scenarios, appeal checklist, and a de-identified case intake template.

## Easy App
- Open `app/index.html` in a browser (no internet needed), or run `sh scripts/open_app.sh`.

## Utilities
```sh
# Peepaw & Meemaw easy check (plain English)
sh scripts/peepaw_meemaw_check.sh

# Check one file (validation + plain-English summary)
sh scripts/check_my_file.sh YOUR_FILE.json

# Make a printable plain-English report
sh scripts/make_report.sh Health/fixtures/claim_fixtures_nsa_oon.json /tmp/nsa-report.md

# Make a safe case folder (de-identified template)
sh scripts/make_case_folder.sh my-case ./cases

# Plain-English summary for an audit JSON file
python3 Health/src/plain_english_summary.py Health/fixtures/claim_fixtures_nsa_oon.json

# Validate audit-output JSON files (structural, stdlib-only)
python3 Health/src/validate_audit_json.py --json Health/fixtures/claim_fixtures_nsa_oon.json

# Refresh MANIFEST.sha256 after tracked gate/manifest changes
sh scripts/refresh_manifest.sh

# Fail-closed promotion gate (manifest + optional attestation + PII scan)
sh scripts/promote_gate.sh --scan-staged

# WC golden replay / baseline CLI
python3 tools/kh_tools/kh_ctl.py golden-replay

# Run all local checks
sh scripts/run_all_checks.sh
```

For plain-language instructions, see `START_HERE.md`.  
For a full "what everything is" map, see `EXPLAINED_FOR_FAMILY.md` and `PROJECT_GUIDE.md`.


## Safety / scope
This project is for audit-engineering and data-quality workflows. It is not legal or medical advice. Validate outputs against source records and applicable regulations before use.
