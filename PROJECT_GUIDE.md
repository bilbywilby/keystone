# Keystone Health Project Guide (What Everything Is)

This document explains the full project: what was built, how it works, and where to look.

## Purpose
Keystone Health is a stdlib-only Python audit toolkit for medical claim/bill integrity checks. It focuses on deterministic, evidence-oriented outputs:
- schema validation for audit outputs
- statutory/rule findings (PA/Federal references)
- appeal/IDR packet rendering
- fixture/resource integrity (hash manifests, JSON safety checks)
- plain-English summaries for non-technical users

## Current status (local repo state)
- Git repo: yes (`master`)
- Remote: `origin https://github.com/bilbywilby/keystone.git` (pushed)
- Python: stdlib-only (no runtime dependencies)
- Tests: unittest suites under `Health/tests/` + root guard

## How to run (operator)
```sh
# Easy mode
sh scripts/peepaw_meemaw_check.sh
sh scripts/check_my_file.sh Health/fixtures/claim_fixtures_nsa_oon.json

# Full checks
python3 Health/src/fixtures_manifest_tool.py verify --json
sh scripts/verify_manifest_gate.sh
PYTHONPATH="Health:Health/src" python3 -m unittest discover -s Health/tests -p "test_*.py" -v
python3 -m unittest test_manifest_and_leak_guard -v
# or
sh scripts/run_all_checks.sh
```

## Key components

### 1) Audit engine / schema / CLI (`Health/src/`)
- `audit_engine.py` — core audit evaluation engine.
- `schema.py` — claim record schema/normalization helpers.
- `cli_driver.py` — CLI entry (`appeal-packet`, report generation, error summary support).
- `appeal_idr_packet.py` — appeal/IDR markdown packet rendering.
- `appeal_packet_io.py` — safe/atomic packet + sidecar writing.
- `validate_audit_json.py` — real-world structural validator for audit-output JSON files (`--json` receipt).
- `plain_english_summary.py` — plain-English summary for audit-output or raw claim fixture files.
- `fixtures_manifest_tool.py` — fixture manifest populate/verify (hash/bytes/record-count, orphan/symlink/BOM/duplicate-key guards).
- `validation_summary.py` — stderr validation summary formatter (keeps stdout clean for JSON).
- `outlier_detection.py`, `denial_blacklist.py`, `dedup_hashing.py`, `path_utils.py` — support logic.

### 2) Fixtures (`Health/fixtures/`)
Audit-output fixtures (schema-validated examples):
- `claim_fixtures_timely_filing.json` — CO-29 / timely filing (PA_SOL_EXPIRED).
- `claim_fixtures_duplicate_denial.json` — CO-18 duplicate denial (documented rationale).
- `claim_fixtures_auth_denial.json` — CO-197 missing prior auth (documented rationale).
- `claim_fixtures_nsa_oon.json` — NSA OON balance-billing (`NSA_45CFR149_BALANCE_BILL`).
- `claim_fixtures_501r_eca.json` — 501(r) ECA/FAP timing (`IRS_501R_ECA_BREACH`).
- `claim_fixtures_pa_act252_idr.json` — PA Act 252 / IDR escalation (`PA_ACT252_IDR`).
- `claim_fixtures_sb1071_coinsurance.json` — PA SB1071 coinsurance discrepancy (`PA_SB1071_COINSURANCE`).
- Existing fixtures: baseline/multiline/COB/zero-payment/FDCPA scenarios.

Raw claim fixtures also exist (e.g., `claim_fixtures.json`) for engine/CLI flows.

`fixtures_manifest.json` is the byte/sha256/record-count ledger for fixture JSON files.

### 3) Reference resources (`Health/resources/`)
- `pa_reference_data.json` — PA/federal reference anchors (SOL, FDCPA/FCEUA, NSA, 501(r)).
- `cpt_modifier_reference.json` — CPT/HCPCS modifier examples.
- `denial_reason_codes.json` — CARC/RARC examples.
- `ncci_ptp_reference.json` — NCCI PTP-style examples.
- `place_of_service_codes.json` — POS examples.
- `health_audit_rules.json` — operational rule references.
- `payer_denial_scenarios.json` — synthetic denial scenarios.
- `appeal_checklist_reference.json` — appeal/IDR evidence checklist.
- `case_intake_template.json` — de-identified intake template.
- `sample_eob_835_reference.json` — synthetic EOB/835-style example.
- `common_words_plain_english.json` — plain-English terms.

### 4) Tests (`Health/tests/`)
Includes schema/determinism/manifest/resource/CLI tests (stdlib unittest). Notable:
- `test_claim_fixtures_schema.py` — audit-output schema validator + contract tests.
- `test_fixtures_manifest.py` — manifest tool contract/integrity tests.
- `test_validation_summary.py` — stderr summary contract.
- `test_resources_integrity.py` — JSON/metadata/no-float-cents checks for resources.

### 5) Integrity / CI
- `MANIFEST.sha256` — tracked artifact hash ledger.
- `test_manifest_and_leak_guard.py` — required manifest entries + hash match + leak marker guard.
- `scripts/verify_manifest_gate.sh` — read-only gate (manifest verify + selected tests + manifest subset check).
- `scripts/refresh_manifest.sh` — regenerates manifest hashes for tracked gate artifacts and re-runs guards.
- `.github/workflows/fixtures_manifest_gate.yml` — CI gate (read-only; no populate/--sync-orphans).
- `.git/hooks/pre-commit` and `scripts/hooks/pre-commit` — local guard before commit.

## Real-world rule/scenario coverage added
- Timely filing / SOL documentation (`PA_SOL_EXPIRED`, CO-29)
- Duplicate denial rationale (`DENIAL_RATIONALE_INTEGRITY`, CO-18)
- Missing authorization (`DENIAL_RATIONALE_INTEGRITY`, CO-197)
- NSA OON balance billing (`NSA_45CFR149_BALANCE_BILL`)
- 501(r) ECA/FAP timing (`IRS_501R_ECA_BREACH`)
- PA Act 252 / IDR escalation (`PA_ACT252_IDR`)
- PA SB1071 coinsurance discrepancy (`PA_SB1071_COINSURANCE`)

## Safety boundaries
- No real PHI/PII/secrets in repo.
- Integer cents for money fields (`*_cents`).
- JSON fixtures/resources must remain strict JSON (no BOM/comments).
- CI is read-only for manifest verification (no auto-populate/sync).

## Known limits
- This is an audit support tool, not legal/medical advice.
- `validate_audit_json.py` is a structural validator for audit-output JSON; full contract tests live in `Health/tests/`.
- Raw claim fixture formats differ from audit-output fixture formats by design.
