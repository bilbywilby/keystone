# Project Scaffold

## One-command entry points
| Command | Purpose |
|---|---|
| `sh scripts/peepaw_meemaw_check.sh` | Friendly plain-English check |
| `sh scripts/fold_all_in.sh` | Full maintainer fold-in (validate fixtures, manifest verify, negative tests, unit tests, guard, wiki validation) |
| `PYTHONDONTWRITEBYTECODE=1 sh scripts/run_all_checks.sh` | Full integrity gate |
| `sh scripts/refresh_manifest.sh` | Refresh `MANIFEST.sha256` for guarded artifacts (local only) |

## Directory map
- `Health/src/` — stdlib-only engine/tools
- `Health/tests/` — unittest suites
- `Health/fixtures/` — JSON fixtures + fixture manifest
- `Health/resources/` — references/templates/playbooks
- `scripts/` — operational scripts (all tracked scripts are manifest-guarded)
- `docs/` + `docs/wiki/` — guides and wiki source
- `app/` — offline browser UI
- `.github/workflows/` — read-only CI gates

## Fold-in checklist (when adding files)
1. Add code/doc/fixture.
2. Add/update tests (and golden matrix if fixture scenario).
3. Run `sh scripts/fold_all_in.sh`.
4. If guarded artifacts changed: `sh scripts/fold_all_in.sh --refresh-manifest` (or `sh scripts/refresh_manifest.sh`).
5. Run `PYTHONDONTWRITEBYTECODE=1 sh scripts/run_all_checks.sh`.
6. Commit with evidence.

## Wilds scaffold (beta)
Stdlib-only experimental modules (scaffolded, test-smoke-covered):
- `Health/src/intake_redact.py` — de-identify/redact obvious PHI keys
- `Health/src/denial_sim.py` — deterministic denial scenario variants
- `Health/src/appeal_packet_gate.py` — evidence-gated packet readiness
- `Health/src/provenance.py` — finding-to-authority hash provenance
- `Health/src/pack_oracle.py` — fail-closed pack risk gate
- `Health/src/case_vault.py` — hash-chained local case ledger
- `Health/src/call_script.py` — plain-English call scripts by denial code
- `Health/src/rule_pack_import.py` — hash-verified offline rule pack import
- `app/sankey_delta.js` — integer-cent EOB delta helper
- `Health/src/unknowns_ledger.py` — fail-closed UNVERIFIED_CONTRACT_TERM JSONL ledger (deterministic blocker_id, no silent zeroing, append/load/compact/gate/exposure-bounds)
- `scripts/compact_unknowns_ledger.py` — atomic open/resolved compaction CLI
- `Health/src/unknowns_ledger_patch.py` — append-only VoB patch schema/applier (CAS, hash-bound evidence, deterministic patch_id)
- `Health/src/vob_prompt_synth.py` — groups unresolved blockers into deterministic EN/ES VoB call-sheet plan (no PHI)
- `Health/src/vob_prompt_generator.py` — deterministic VoB prompt sheets (Decimal USD formatting, null=UNSPECIFIED, stable VOB-* id, fail-closed validation)
- `scripts/generate_vob_prompts.py` — CLI to generate PHI-free VoB prompt sheets (JSON/MD) from unknowns ledger
- `Health/tests/test_generate_vob_prompts_cli.py` — CLI tests for VoB prompt generation
- `Health/tests/test_vob_prompt_generator.py` — VoB generator tests
- `Health/tests/test_unknowns_ledger_wildcards.py` — gate/compaction/synth/adversarial mutation tests
- `Health/tests/test_unknowns_ledger_patch.py` — patch schema/apply/gate tests
- `scripts/apply_unknowns_patches.py` — apply patches to ledger -> materialized JSONL (fail-closed)
- `scripts/gate_unknowns_export.py` — fail-closed appeal/IDR export gate (unresolved HARD_BLOCKs / optional patch apply / evidence allowlist)
- `Health/tests/test_unknowns_gate_and_patch_cli.py` — gate + patch CLI end-to-end tests
- `Health/tests/test_unknowns_ledger_jsonl.py` — JSONL schema/validation tests
- `scripts/validate_unknowns_jsonl.py` — CLI validator/gate for unknowns_ledger.jsonl
- `Health/tests/test_validate_unknowns_jsonl.py` — CLI validator tests
- `Health/src/differential_replay.py` — DR-01..05 fail-closed claim-row differential replay (cent/rule/GPCI drift, PII guard, deterministic digest)
- `Health/tests/test_wildcard_differential_replay.py` — DR matrix tests
- `Health/src/ast_rule_pruner.py` — RP-01..05 AST dead-rule pruner (stdlib-import gate, dynamic-ref fail-closed)
- `Health/tests/test_wildcard_ast_rule_pruner.py` — RP matrix tests
- `Health/src/idr_compiler.py` — IDR-01..05 fail-closed evidence-linked packet compiler (hash/path/cents/PII guards, deterministic packet_sha256)
- `Health/tests/test_wildcard_idr_compiler.py` — IDR matrix tests
- `scripts/replay_pa_audit_deltas.py` — differential replay harness for FMV/GPCI/NCCI-like expected deltas (JSONL)
- `Health/tests/test_replay_pa_audit_deltas.py` — replay harness tests
- `Health/resources/vob_checklist_en_es.md` / `.json` — bilingual VoB call checklist mapped to `vob_prompt_key`
- `Health/src/benefit_bunching.py` — integer-cents timing simulator
- `Health/tests/test_wilds_scaffold.py` — smoke tests
- `Health/tests/test_unknowns_and_bunching.py` — unknowns/bunching tests
- `Health/tests/test_adversarial_malformed_inputs.py` — malformed-input fail-closed tests

## 2026-12 upgrades (this pass)
- `Health/src/denial_blocker_matrix.py` — denial-code + blocker co-occurrence matrix with k-anonymity suppression (no telemetry)
- `Health/tests/test_denial_blocker_matrix.py` — matrix tests
- `scripts/promote_pack_check.sh` — fail-closed MPFS/GPCI/NCCI pack promotion preflight
- `app/triage.html` — offline bilingual 48dp+ Top 3 Blockers / Top 3 Variances triage view (linked from app/index.html)
- `scripts/run_case_audit.sh` — one-command real-world case audit (validate + plain report + optional unknowns gate/VoB prompts + receipt; fail-closed on HARD_BLOCKs)
- `Health/src/metadata_correlations.py` — scrubbed denial/blocker co-occurrence + association datasets (k-anonymity suppression; no causal claims)
- `Health/tests/test_metadata_correlations.py` — metadata correlation tests
- `scripts/generate_metadata_correlations.py` — local JSON/CSV correlation dataset generator (fail-closed)
- `docs/REAL_WORLD_CORRELATION_USE_CASES.md` — real-world scrubbed-data use cases for correlation datasets
- `scripts/denial_blocker_matrix_report.py` — local denial x blocker matrix CLI (JSON/CSV, k-suppressed)
- `scripts/make_case_evidence_checklist.py` — plain-English case evidence checklist from unknowns ledger (PHI-free)
- `scripts/build_case_bundle.py` — deterministic local case bundle packager with SHA-256 manifest (fail-closed, no PHI)
- `Health/src/action_queue.py` — deterministic blocker-to-action queue (HARD_BLOCK priority, fail-closed)
- `Health/src/deadline_metadata.py` — fail-closed date-window metadata calculator (no legal advice, no guessing)
- `Health/src/contradiction_detector.py` — fail-closed contradiction checks (cents mismatch / unresolved hard-block export block)
- `Health/tests/test_wildcard_scaffold_2.py` — tests for action queue/deadline/contradiction
- `scripts/action_queue_report.py` — action queue CLI
- `scripts/check_contradictions.py` — fail-closed contradiction check CLI (claim/ledger/packet)
- `scripts/reality_pack_runner.sh` — representative real-world case-audit smoke regression runner
