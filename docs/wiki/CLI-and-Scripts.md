# CLI and Scripts

## Easy / family
- `sh scripts/peepaw_meemaw_check.sh` — friendly health check.
- `sh scripts/check_my_file.sh YOUR_FILE.json` — validate + plain-English summary.
- `sh scripts/make_report.sh INPUT.json OUTPUT.md` — printable plain-English Markdown report.
- `sh scripts/make_case_folder.sh my-case ./cases` — safe de-identified case folder.

## Core
- `python3 Health/src/fixtures_manifest_tool.py verify --json`
- `python3 Health/src/validate_audit_json.py --json <audit_json>`
- `python3 Health/src/plain_english_summary.py <audit_json>`
- `python3 -m src.cli_driver appeal-packet ...` (see `Health/docs/cli_driver.md`)

## Maintenance
- `sh scripts/verify_manifest_gate.sh`
- `sh scripts/refresh_manifest.sh`
- `sh scripts/run_all_checks.sh`
