# Upgrade Manifest (scripts + key project files)

<!--
Purpose: Concrete per-file upgrade/review manifest for the repo.
Use case: Evidence for "upgraded versions of all files and scripts" request.
Policy: Safe upgrades only; no behavior-breaking rewrites; tests/gates must pass.
-->

## Summary

- Scripts inventoried: **38** (all listed below).
- Key project files inventoried: **211** (all listed below).
- Safe consistency upgrades applied where needed (headers/umask/links/status tooling).
- New usable CLIs: `generate_vob_prompts.py`, `gate_unknowns_export.py`, `compact_unknowns_ledger.py`, `promote_pack_check.sh`, `run_case_audit.sh`, `build_case_bundle.py`, `generate_metadata_correlations.py`, `denial_blocker_matrix_report.py`, `make_case_evidence_checklist.py`, `action_queue_report.py`, `check_contradictions.py`, `reality_pack_runner.sh`.
- No destructive mass rewrite of passing engine logic; behavior-preserving changes only.

## Scripts (all)

| Script | Status | Notes |
|---|---|---|
| `scripts/action_queue_report.py` | upgraded | New deterministic blocker action-queue CLI. |
| `scripts/apply_unknowns_patches.py` | reviewed | Reviewed: header/safety/contract consistent or no safe change needed this pass. |
| `scripts/build_case_bundle.py` | upgraded | New deterministic case bundle packager with SHA-256 manifest (fail-closed). |
| `scripts/check_action_pins.sh` | upgraded | Standardized Purpose/Use/Example/Note header (behavior unchanged). |
| `scripts/check_contradictions.py` | upgraded | New fail-closed contradiction check CLI (claim/ledger/packet). |
| `scripts/check_my_file.sh` | reviewed | Reviewed: header/safety/contract consistent or no safe change needed this pass. |
| `scripts/compact_unknowns_ledger.py` | upgraded | New atomic compaction CLI (open/resolved split, symlink-refused). |
| `scripts/denial_blocker_matrix_report.py` | upgraded | New denial x blocker matrix CLI (JSON/CSV, k-suppressed). |
| `scripts/fold_all_in.sh` | reviewed | Reviewed: header/safety/contract consistent or no safe change needed this pass. |
| `scripts/gate_unknowns_export.py` | upgraded | New fail-closed appeal/IDR export gate CLI (hard-blocks + optional patch/evidence checks). |
| `scripts/generate_metadata_correlations.py` | upgraded | New local JSON/CSV metadata-correlation dataset generator (scrubbed, k-suppressed). |
| `scripts/generate_vob_prompts.py` | upgraded | New CLI to generate PHI-free VoB prompt sheets (JSON/MD) from unknowns ledger. |
| `scripts/hooks/pre-commit` | upgraded | Added umask 077 + Purpose/Use/Example header (behavior unchanged). |
| `scripts/make_case_evidence_checklist.py` | upgraded | New plain-English case evidence checklist from unknowns ledger (PHI-free). |
| `scripts/make_case_folder.sh` | reviewed | Reviewed: header/safety/contract consistent or no safe change needed this pass. |
| `scripts/make_report.sh` | reviewed | Reviewed: header/safety/contract consistent or no safe change needed this pass. |
| `scripts/open_app.sh` | upgraded | Added umask 077 + header note (behavior unchanged). |
| `scripts/peepaw_meemaw_check.sh` | reviewed | Reviewed: header/safety/contract consistent or no safe change needed this pass. |
| `scripts/pii_salt_canary.py` | reviewed | Reviewed: header/safety/contract consistent or no safe change needed this pass. |
| `scripts/project_status.sh` | upgraded | New read-only status script (added this pass). |
| `scripts/promote_pack_check.sh` | upgraded | New fail-closed MPFS/GPCI/NCCI pack promotion preflight script. |
| `scripts/reality_pack_runner.sh` | upgraded | New representative real-world case-audit smoke regression runner. |
| `scripts/refresh_manifest.sh` | reviewed | Reviewed: header/safety/contract consistent or no safe change needed this pass. |
| `scripts/replay_pa_audit_deltas.py` | reviewed | Reviewed: header/safety/contract consistent or no safe change needed this pass. |
| `scripts/run_all_checks.sh` | reviewed | Reviewed: header/safety/contract consistent or no safe change needed this pass. |
| `scripts/run_case_audit.sh` | upgraded | Upgraded one-command case audit (emits checklist/action queue/bundle manifest). |
| `scripts/run_manifest_negative_tests.sh` | reviewed | Reviewed: header/safety/contract consistent or no safe change needed this pass. |
| `scripts/sync_wiki.sh` | reviewed | Reviewed: header/safety/contract consistent or no safe change needed this pass. |
| `scripts/test_branch_detection.sh` | upgraded | Added Purpose/Use/Example header (behavior unchanged). |
| `scripts/validate_all_fixtures.sh` | reviewed | Reviewed: header/safety/contract consistent or no safe change needed this pass. |
| `scripts/validate_unknowns_jsonl.py` | reviewed | Reviewed: header/safety/contract consistent or no safe change needed this pass. |
| `scripts/verify_manifest_and_leaks.sh` | reviewed | Reviewed: header/safety/contract consistent or no safe change needed this pass. |
| `scripts/verify_manifest_gate.sh` | reviewed | Reviewed: header/safety/contract consistent or no safe change needed this pass. |
| `scripts/verify_mpfs_gpci_ncci_pack_diff.py` | reviewed | Reviewed: header/safety/contract consistent or no safe change needed this pass. |
| `scripts/verify_pack_diff.py` | reviewed | Reviewed: header/safety/contract consistent or no safe change needed this pass. |
| `scripts/verify_sync_script.sh` | upgraded | Added Purpose/Use/Example header (behavior unchanged). |
| `scripts/verify_wiki.sh` | upgraded | Added Purpose/Use/Example header (behavior unchanged). |
| `scripts/wilds_demo.sh` | reviewed | Reviewed: header/safety/contract consistent or no safe change needed this pass. |

## Key project files (all inventoried)

| File | Status | Notes |
|---|---|---|
| `README.md` | upgraded | Added architecture/status/upgrade-manifest links + quick status command (behavior/docs upgrade). |
| `START_HERE.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `PROJECT_GUIDE.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `EXPLAINED_FOR_FAMILY.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `CONTRIBUTING.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `SECURITY.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `LICENSE` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `HANDOVER.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `keystone_health_audit_engine_apa.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `.editorconfig` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `.gitattributes` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `.gitignore` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `MANIFEST.sha256` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `docs/FILE_GUIDE.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `docs/PROJECT_ARCHITECTURE_STATUS.md` | upgraded | New architecture/status/mermaid/GitHub-tracking doc (added this pass). |
| `docs/QUICK_REFERENCE.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `docs/README.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `docs/REAL_WORLD_CORRELATION_USE_CASES.md` | upgraded | New real-world use cases for scrubbed correlation datasets. |
| `docs/SCAFFOLD.md` | upgraded | Updated with new modules/scripts/triage view. |
| `docs/UPGRADE_MANIFEST.md` | upgraded | New per-file upgrade/review manifest (this file). |
| `docs/USE_CASES.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `docs/diagrams/gate_pipeline.mmd` | upgraded | New mermaid script (added this pass). |
| `docs/diagrams/repo_architecture.mmd` | upgraded | New mermaid script (added this pass). |
| `docs/diagrams/unknowns_lifecycle.mmd` | upgraded | New mermaid script (added this pass). |
| `docs/project_status_snapshot.json` | upgraded | New machine-readable status snapshot (added this pass). |
| `docs/scaffold_steps/NEXT_10_STEPS.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `docs/wiki/Appeal-Checklist.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `docs/wiki/CLI-and-Scripts.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `docs/wiki/Check-a-File.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `docs/wiki/Common-Bill-Words.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `docs/wiki/Denial-Playbook.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `docs/wiki/Dispute-Letter-Template.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `docs/wiki/File-Guide.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `docs/wiki/Fixtures-and-Resources.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `docs/wiki/For-Peepaw-and-Meemaw.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `docs/wiki/Home.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `docs/wiki/How-To-Read-EOB.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `docs/wiki/How-To-Use-The-App.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `docs/wiki/Integrity-and-Safety.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `docs/wiki/Make-a-Case-Folder.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `docs/wiki/Phone-Script.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `docs/wiki/Printable-Report.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `docs/wiki/Project-Map.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `docs/wiki/Quick-Reference.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `docs/wiki/Quick-Start.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `docs/wiki/Real-World-Scenarios.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `docs/wiki/Real-World-Use-Cases.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `docs/wiki/Sample-Case-Walkthrough.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `docs/wiki/Troubleshooting.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `docs/wiki/Use-On-Phone-Termux.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `app/README.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `app/index.html` | upgraded | Upgraded with link to triage view. |
| `app/sankey_delta.js` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `app/triage.html` | upgraded | New offline bilingual 48dp+ Top 3 Blockers / Top 3 Variances triage view. |
| `.github/workflows/fixtures_manifest_gate.yml` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `.github/workflows/sync-wiki.yml` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/CHANGELOG.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/benchmarks/default.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/docs/cli_driver.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/fixtures/README.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/fixtures/claim_fixtures.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/fixtures/claim_fixtures_501r_eca.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/fixtures/claim_fixtures_advanced_cob.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/fixtures/claim_fixtures_auth_denial.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/fixtures/claim_fixtures_clean_pass.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/fixtures/claim_fixtures_denial_sim_co_16.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/fixtures/claim_fixtures_denial_sim_co_197.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/fixtures/claim_fixtures_denial_sim_cob.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/fixtures/claim_fixtures_denial_sim_nsa.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/fixtures/claim_fixtures_denial_sim_pr_96.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/fixtures/claim_fixtures_duplicate_denial.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/fixtures/claim_fixtures_fdpa_scenario.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/fixtures/claim_fixtures_medicare_cob_secondary.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/fixtures/claim_fixtures_missing_info_denial.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/fixtures/claim_fixtures_multiline.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/fixtures/claim_fixtures_multiline_reconciled.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/fixtures/claim_fixtures_noncovered_denial.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/fixtures/claim_fixtures_nsa_oon.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/fixtures/claim_fixtures_pa_act252_idr.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/fixtures/claim_fixtures_sb1071_coinsurance.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/fixtures/claim_fixtures_timely_filing.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/fixtures/claim_fixtures_zero_payment_doc.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/fixtures/fixtures_manifest.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/fixtures/packs_mpfs/current/gpci.jsonl` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/fixtures/packs_mpfs/current/mpfs.jsonl` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/fixtures/packs_mpfs/current/ncci_ptp.jsonl` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/fixtures/packs_mpfs/current/pack.manifest.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/fixtures/packs_mpfs/prev/gpci.jsonl` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/fixtures/packs_mpfs/prev/mpfs.jsonl` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/fixtures/packs_mpfs/prev/ncci_ptp.jsonl` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/fixtures/packs_mpfs/prev/pack.manifest.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/packets/501R-2023-042.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/packets/501R-2023-042_APPEAL_IDR_PACKET.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/packets/501R-2023-042_qpa_mpfs.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/packets/APPEAL_IDR_PACKET_TEMPLATE.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/packets/EXP-2023-001.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/packets/EXP-2023-001_APPEAL_IDR_PACKET.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/packets/EXP-2023-001_qpa_mpfs.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/packets/NSA-2023-017.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/packets/NSA-2023-017_APPEAL_IDR_PACKET.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/packets/NSA-2023-017_qpa_mpfs.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/resources/README.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/resources/appeal_checklist_reference.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/resources/appeal_timeline_reference.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/resources/case_intake_template.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/resources/common_words_plain_english.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/resources/cpt_modifier_reference.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/resources/denial_playbook.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/resources/denial_reason_codes.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/resources/dispute_letter_template.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/resources/financial_assistance_501r_checklist.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/resources/golden_claim_matrix.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/resources/health_audit_rules.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/resources/insurance_call_log_template.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/resources/ncci_ptp_reference.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/resources/pa_reference_data.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/resources/payer_denial_scenarios.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/resources/phone_script_plain_english.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/resources/place_of_service_codes.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/resources/project_profile.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/resources/sample_case_walkthrough.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/resources/sample_eob_835_reference.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/resources/vob_checklist_en_es.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/resources/vob_checklist_en_es.md` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/__init__.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/action_queue.py` | upgraded | New deterministic blocker-to-action queue (HARD_BLOCK priority, fail-closed). |
| `Health/src/appeal_idr_packet.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/appeal_packet_gate.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/appeal_packet_io.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/ast_rule_pruner.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/audit_engine.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/audit_engine_output.schema.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/benefit_bunching.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/call_script.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/case_vault.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/cli_driver.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/contradiction_detector.py` | upgraded | New fail-closed contradiction checks (cents mismatch / unresolved hard-block export block). |
| `Health/src/deadline_metadata.py` | upgraded | New fail-closed date-window metadata calculator (no legal advice, no guessing). |
| `Health/src/dedup_hashing.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/denial_blacklist.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/denial_blocker_matrix.py` | upgraded | New denial-code + blocker co-occurrence matrix with k-anonymity suppression (no telemetry). |
| `Health/src/denial_sim.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/differential_replay.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/fixtures_manifest.schema.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/fixtures_manifest_tool.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/idr_compiler.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/intake_redact.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/make_plain_report.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/metadata_correlations.py` | upgraded | New scrubbed denial/blocker co-occurrence + association datasets (k-suppressed, non-causal). |
| `Health/src/outlier_detection.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/pack_oracle.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/path_utils.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/plain_english_summary.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/provenance.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/raw_claim_input.schema.json` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/report_common.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/rule_pack_import.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/schema.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/unknowns_ledger.py` | upgraded | Upgraded with compact_jsonl(), unresolved_hard_blocks(), exposure_bounds_report() fail-closed helpers. |
| `Health/src/unknowns_ledger_patch.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/validate_audit_json.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/validation_summary.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/vob_prompt_generator.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/src/vob_prompt_synth.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_adversarial_malformed_inputs.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_appeal_idr_packet.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_appeal_packet_io.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_claim_fixtures_cli_determinism.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_claim_fixtures_cli_determinism_all_fixtures.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_claim_fixtures_disk.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_claim_fixtures_disk_validation.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_claim_fixtures_multiline.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_claim_fixtures_schema.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_cli_driver_contract.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_co16_and_cob_fixtures.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_compact_unknowns_cli.py` | upgraded | New tests for compact_unknowns_ledger.py CLI. |
| `Health/tests/test_denial_blocker_matrix.py` | upgraded | New tests for denial/blocker co-occurrence matrix. |
| `Health/tests/test_denial_sim_fixtures.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_fixtures_manifest.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_fixtures_manifest_cli_missing.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_fixtures_manifest_cli_orphan.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_fixtures_manifest_cli_tamper.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_fixtures_manifest_cli_unsorted.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_fixtures_manifest_hardening.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_generate_vob_prompts_cli.py` | upgraded | New end-to-end tests for generate_vob_prompts.py CLI. |
| `Health/tests/test_golden_claim_matrix.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_metadata_correlations.py` | upgraded | New tests for metadata correlation datasets. |
| `Health/tests/test_mpfs_gpci_ncci_pack_diff.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_negative_invariants_repo_compat.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_pack_diff_verifier.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_plain_report_golden.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_raw_claim_fixtures.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_replay_pa_audit_deltas.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_report_tools.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_resolve_exhibit_digest.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_resources_integrity.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_sol_math.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_unknowns_and_bunching.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_unknowns_gate_and_patch_cli.py` | upgraded | New end-to-end tests for gate_unknowns_export.py and apply_unknowns_patches.py. |
| `Health/tests/test_unknowns_ledger_jsonl.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_unknowns_ledger_patch.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_unknowns_ledger_wildcards.py` | upgraded | Upgraded with exposure-bounds no-guessing coverage. |
| `Health/tests/test_validate_unknowns_jsonl.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_validation_summary.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_vob_prompt_generator.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_wildcard_ast_rule_pruner.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_wildcard_differential_replay.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_wildcard_idr_compiler.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/tests/test_wildcard_scaffold_2.py` | upgraded | New tests for action queue/deadline metadata/contradiction detector. |
| `Health/tests/test_wilds_scaffold.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |
| `Health/verify_implementation.py` | reviewed | Reviewed: present/consistent; no safe content rewrite required this pass. |

## Verification

```sh
TMPDIR=/data/user/0/ai.antigem/files/usr/tmp/opencode PYTHONDONTWRITEBYTECODE=1 sh scripts/run_all_checks.sh
sh scripts/project_status.sh
```
