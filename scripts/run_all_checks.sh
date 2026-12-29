#!/data/user/0/ai.antigem/files/usr/bin/bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 LC_ALL=C
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

python3 scripts/check_frontend_checklist_gate.py --gate docs/frontend_checklist_gate.json --waivers config/waivers.json
python3 scripts/audit_frontend_gates.py --config config/checklist_gates.json --asset-root app --html app/index.html --html app/triage.html --html app/404.html
python3 scripts/check_compliance_matrix.py --repo-root .
python3 scripts/check_references_drift.py --references Health/resources/REFERENCES.csv --scan Health/resources --scan docs
python3 scripts/check_references_format.py --references Health/resources/REFERENCES.csv
python3 scripts/validate_rules.py --rules Health/resources/statute_rules.sample.json
python3 -m unittest tests.test_frontend_checklist_gate tests.test_audit_frontend_gates tests.test_compliance_matrix_gate tests.test_references_drift tests.test_bundle_reviewer_packet_gates tests.test_deadline_ics_reminders tests.test_new_scaffolds tests.test_more_scaffolds tests.test_remaining_scaffolds tests.test_rule_schema_and_boundaries tests.test_rule_compiler tests.test_statute_radar tests.test_audit_report_diff tests.test_carc_suggestion tests.test_reprice_csv_and_fuzz_check tests.test_references_format tests.test_claim_sanity_check tests.test_appeal_required_fields tests.test_wildcard_bundle tests.test_golden_outputs tests.test_triage_bill_wizard_script tests.test_practice_scenarios tests.test_wildcard_10 tests.test_intake_gate tests.test_extract_snapshot tests.test_claim_intake_pipeline -v
sh scripts/triage_bill_wizard_models.sh .
sh scripts/check_fold_drift_defaults.sh
sh scripts/wildcard_gates.sh
sh scripts/wc_replay_check.sh
echo "ALL CHECKS OK"
