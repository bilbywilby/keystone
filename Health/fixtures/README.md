# Fixtures

JSON fixtures used by schema/CLI/manifest tests.

## Files
- `claim_fixtures.json` — baseline 3-record fixtures.
- `claim_fixtures_multiline.json` — multiline scenarios (split modifiers, NCCI/PTP bundling, COB).
- `claim_fixtures_multiline_reconciled.json` — reconciled COB variant.
- `claim_fixtures_advanced_cob.json` — advanced COB scenario.
- `claim_fixtures_zero_payment_doc.json` — zero-payment with documented rationale.
- `claim_fixtures_fdpa_scenario.json` — FDCPA/time-barred scenario.
- `claim_fixtures_timely_filing.json` — timely filing / CO-29 denial scenario (SOL/timely-filing documentation).
- `claim_fixtures_duplicate_denial.json` — duplicate claim denial scenario (CO-18) with documented rationale.
- `claim_fixtures_auth_denial.json` — missing prior authorization denial scenario (CO-197) with documented rationale.
- `claim_fixtures_nsa_oon.json` — NSA OON emergency balance-billing scenario (45 CFR Part 149 / QPA).
- `claim_fixtures_501r_eca.json` — 501(r) FAP/ECA timeline breach scenario (extraordinary collection action).
- `claim_fixtures_pa_act252_idr.json` — PA Act 252 / IDR escalation scenario.
- `claim_fixtures_sb1071_coinsurance.json` — PA SB1071 coinsurance discrepancy scenario.
- `claim_fixtures_clean_pass.json` — clean in-network example with no findings (reconciles).
- `claim_fixtures_noncovered_denial.json` — non-covered denial (CO-96) example (verify benefit/coding).
- `claim_fixtures_missing_info_denial.json` — missing-info denial (CO-16) example (correct/resubmit with documentation).
- `claim_fixtures_medicare_cob_secondary.json` — Medicare primary + secondary COB coordination (reconciled).
- `fixtures_manifest.json` — byte/sha256 ledger for fixture files (managed by `Health/src/fixtures_manifest_tool.py`).

## Verify
```sh
python3 Health/src/fixtures_manifest_tool.py verify --json
sh scripts/verify_manifest_gate.sh
```
