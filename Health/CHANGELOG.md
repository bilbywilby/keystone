# ==============================================================================
# Health/CHANGELOG.md
# Changelog for Keystone Health Forensic Audit Engine
# ==============================================================================
#
# This file documents all notable changes to the Keystone Health Forensic
# Audit Engine project. Changes are tracked per version with dates.
#
# Version Format:
#   vMAJOR.MINOR.PATCH (YYYY-MM-DD)
#
# v1.1.0 (2026-12-26)
#   - Enhanced CLI driver with appeal-packet subcommand and Markdown help text
#   - Added cob_loop_2430 validation to schema and validator
#     (zero-balance identities, strict integer-cent checks)
#   - Added record_id and fixture_family support at root and metadata levels
#   - Normalized multiline fixture files with consistent ID naming
#     (EXP-2023-001-ML, NSA-2023-017-ML, 501R-2023-042-ML)
#   - Added 5 new real-world fixture scenarios
#     (advanced COB, zero-payment documented rationale, FDCPA time-barred debt)
#   - Extended validator with RECORD_ID_RE, FIXTURE_FAMILY_RE,
#     and _validate_root_and_metadata_ids()
#   - Added 5 new test functions across multiline and CLI contract test suites
#   - Improved symlink/refusal error messages throughout fixture loader
#
# v1.0.0 (2026-12-25)
#   - Initial release: APA-style technical document, JSON schema, base validator,
#     3 core fixture records
#   - CLI driver with appeal-packet subcommand
#   - 16 test cases in test_sol_math.py baseline
#   - 3 multiline fixture records (split modifiers, NCCI PTP, COB secondary loop)
#
# Source: auto-generated from on-disk artifact timestamps
#
# ==============================================================================

# Changelog

## v1.1.0 (2026-12-26)
- Added `Health/src/fixtures_manifest_tool.py` (stdlib) to populate/verify `Health/fixtures/fixtures_manifest.json` (sha256_raw_utf8 + byte_length, atomic writes, orphan refusal/sync, optional --schema cross-check, --json receipts, stream isolation).
- Added `Health/fixtures/fixtures_manifest.json` + `Health/src/fixtures_manifest.schema.json`; added manifest contract tests and leak/manifest guard.
- Added `scripts/verify_manifest_gate.sh` and `.github/workflows/fixtures_manifest_gate.yml` (read-only CI gate; no populate/--sync-orphans in CI).
- Restored `Health/src/validation_summary.py` (zero-dep stderr formatter) and added contract tests.

* Enhanced CLI driver with `appeal-packet` subcommand and Markdown help text
* Added `cob_loop_2430` validation to schema and validator (zero-balance identities, strict integer-cent checks)
* Added `record_id` and `fixture_family` support at root and metadata levels
* Normalized multiline fixture files with consistent ID naming (EXP-2023-001-ML, NSA-2023-017-ML, 501R-2023-042-ML)
* Added 5 new real-world fixture scenarios (advanced COB, zero-payment documented rationale, FDCPA time-barred debt)
* Extended validator with `RECORD_ID_RE`, `FIXTURE_FAMILY_RE`, and `_validate_root_and_metadata_ids()`
* Added 5 new test functions across multiline and CLI contract test suites
* Improved symlink/refusal error messages throughout fixture loader

## v1.0.0 (2026-12-25)
* Initial release: APA-style technical document, JSON schema, base validator, 3 core fixture records
* CLI driver with appeal-packet subcommand
* 16 test cases in test_sol_math.py baseline
* 3 multiline fixture records (split modifiers, NCCI PTP, COB secondary loop)

*Source: auto-generated from on-disk artifact timestamps*
