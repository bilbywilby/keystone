#!/bin/sh
set -eu
umask 077

# Purpose: Refresh MANIFEST.sha256 for guarded artifacts and run guard checks.
# Use case: Maintainer updates a guarded file and needs ledger refreshed.
# Example: sh scripts/refresh_manifest.sh
REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$REPO_ROOT"

# Refresh MANIFEST.sha256 for gate-required and key tracked artifacts.
python3 - << 'PY'
import hashlib
from pathlib import Path
root = Path('.')
targets = [
    "LICENSE",
    "briefings/pa-health-public/pa_health_snapshot.schema.json",
    "briefings/pa-health-public/source_digests.json",
    "briefings/pa-health-public/pa_state_closures_2026_2027.json",
    "Health/fixtures/fixtures_manifest.json",
    "Health/src/fixtures_manifest_tool.py",
    "Health/src/validation_summary.py",
    "Health/tests/test_fixtures_manifest.py",
    "Health/tests/test_mpfs_gpci_ncci_pack_diff.py",
    "Health/tests/test_wilds_scaffold.py",
    "Health/tests/test_validate_pa_snapshots.py",
    "Health/tests/test_pa_health_briefing_diff.py",
    "Health/tests/test_pa_appeal_deadlines.py",
    "Health/tests/test_pa_snapshot_schema_consistency.py",
    "Health/tests/test_check_tracked_path_allowlist.py",
    "Health/tests/test_verify_pa_source_digests.py",
    "Health/tests/test_record_pa_source_digest.py",
    "Health/tests/test_pa_briefing_status.py",
    "Health/tests/test_make_release_checkpoint.py",
    "Health/tests/test_check_wiki_links.py",
    "Health/tests/test_start_here.py",
    "Health/tests/test_export_case_packet.py",
    "Health/tests/test_validate_case_bundle.py",
    "Health/tests/test_unknowns_to_questions.py",
    "Health/tests/test_make_case_index.py",
    "Health/tests/test_case_next_steps.py",
    "Health/tests/test_rule_change_blast_radius.py",
    "Health/tests/test_deadline_radar_ics.py",
    "Health/tests/test_adversarial_claim_forge.py",
    "Health/tests/test_plan_type_triage.py",
    "Health/tests/test_letter_linter.py",
    "Health/tests/test_pa_next_steps.py",
    "Health/tests/test_resources_integrity.py",
    "Health/tests/test_validation_summary.py",
    ".github/workflows/fixtures_manifest_gate.yml",
    "scripts/check_action_pins.sh",
    "scripts/check_my_file.sh",
    "scripts/fold_all_in.sh",
    "scripts/wilds_demo.sh",
    "scripts/validate_unknowns_jsonl.py",
    "scripts/replay_pa_audit_deltas.py",
    "scripts/pii_salt_canary.py",
    "scripts/apply_unknowns_patches.py",
    "scripts/project_status.sh",
    "scripts/generate_vob_prompts.py",
    "scripts/gate_unknowns_export.py",
    "scripts/compact_unknowns_ledger.py",
    "scripts/promote_pack_check.sh",
    "scripts/run_case_audit.sh",
    "scripts/start_here.sh",
    "scripts/build_case_bundle.py",
    "scripts/generate_metadata_correlations.py",
    "scripts/denial_blocker_matrix_report.py",
    "scripts/make_case_evidence_checklist.py",
    "scripts/action_queue_report.py",
    "scripts/check_contradictions.py",
    "scripts/reality_pack_runner.sh",
    "scripts/validate_pa_snapshots.py",
    "scripts/pa_health_briefing_diff.py",
    "scripts/check_pa_briefing.py",
    "scripts/check_sensitive_text.py",
    "scripts/check_tracked_path_allowlist.py",
    "scripts/verify_pa_source_digests.py",
    "scripts/record_pa_source_digest.py",
    "scripts/pa_briefing_status.py",
    "scripts/make_release_checkpoint.sh",
    "scripts/export_case_packet.py",
    "scripts/validate_case_bundle.py",
    "scripts/unknowns_to_questions.py",
    "scripts/make_case_index.py",
    "scripts/case_next_steps.py",
    "scripts/deadline_quick.sh",
    "scripts/rule_change_blast_radius.py",
    "scripts/deadline_radar_ics.py",
    "scripts/adversarial_claim_forge.py",
    "scripts/explain_to_peepaw.py",
    "scripts/make_proof_packet.py",
    "scripts/denial_drift_alarm.py",
    "scripts/charity_care_first_pass.py",
    "scripts/plan_type_triage.py",
    "scripts/letter_linter.py",
    "scripts/call_log_append.py",
    "scripts/reconcile_bill_eob.py",
    "scripts/redaction_preview.py",
    "scripts/outcome_loop.py",
    "scripts/price_file_cross_check.py",
    "scripts/renewal_shock_simulator.py",
    "scripts/network_ghost_log.py",
    "scripts/offline_qr_handoff.py",
    "scripts/pa_next_steps.py",
    "scripts/pa_appeal_deadlines.py",
    "scripts/hooks/pre-commit",
    "scripts/make_case_folder.sh",
    "scripts/make_report.sh",
    "scripts/open_app.sh",
    "scripts/peepaw_meemaw_check.sh",
    "scripts/refresh_manifest.sh",
    "scripts/run_all_checks.sh",
    "scripts/run_manifest_negative_tests.sh",
    "scripts/sync_wiki.sh",
    "scripts/test_branch_detection.sh",
    "scripts/validate_all_fixtures.sh",
    "scripts/verify_manifest_and_leaks.sh",
    "scripts/verify_manifest_gate.sh",
    "scripts/verify_mpfs_gpci_ncci_pack_diff.py",
    "scripts/verify_pack_diff.py",
    "scripts/verify_sync_script.sh",
    "scripts/verify_wiki.sh",
    "scripts/check_wiki_links.py",
]
existing = {}
manifest_file = root / 'MANIFEST.sha256'
if manifest_file.exists():
    for line in manifest_file.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if not line:
            continue
        digest, rel = line.split('  ', 1)
        existing[rel] = digest
for rel in targets:
    existing[rel] = hashlib.sha256((root / rel).read_bytes()).hexdigest()
lines = [f"{existing[rel]}  {rel}" for rel in sorted(existing)]
manifest_file.write_text('\n'.join(lines) + '\n', encoding='utf-8')
print(f'updated {len(lines)} entries')
PY

sh scripts/verify_manifest_gate.sh >/dev/null
python3 -m unittest test_manifest_and_leak_guard -v
