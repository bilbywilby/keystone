# Keystone Health — Next 10 Steps Scaffold (status-aware)

<!--
Purpose: deterministic rollout checklist. Stdlib-only, integer cents/Decimal, no PHI,
fail-closed manifests/gates, O_NOFOLLOW/symlink-safe reads where applicable.
-->

1. **[DONE] Differential Claim Replay Harness** — `scripts/replay_pa_audit_deltas.py` + `Health/tests/test_replay_pa_audit_deltas.py` (exact cent/GPCI/NCCI/risk delta checks).
2. **[NEXT] Malformed rate-filing & EOB fuzz fixtures** — add hostile fixtures (truncated/malformed/float/invalid values) and assert fail-closed non-crash handling (exit 1/2 as appropriate).
3. **[DONE/ADAPTED] PII & salt canary gate** — `scripts/pii_salt_canary.py` wired into `scripts/fold_all_in.sh`; scans repo artifacts (fixtures/resources/docs/app) and checks salt mode when configured.
4. **[PARTIAL] Manifest-bound pack diffs** — generic `scripts/verify_pack_diff.py` and MPFS/GPCI/NCCI `scripts/verify_mpfs_gpci_ncci_pack_diff.py` exist; extend only when real pack data lands.
5. **[N/A for this repo now] Loopback-only HUD & bundle attestation** — no HUD/bundle service in this repo; revisit if a local service is added.
6. **[NEXT] Dead-rule/duplicate-helper prune** — AST/reference audit for unreachable/stale helpers and fixture/doc drift; keep changes test-backed.
7. **[DONE] Unknowns ledger gate** — `Health/src/unknowns_ledger.py`, `scripts/validate_unknowns_jsonl.py`, tests, VoB checklist resources.
8. **[DONE/SCAFFOLD] Benefit-bunching & reset simulator** — `Health/src/benefit_bunching.py` (integer cents) + tests; expand with PA-specific disclosure flags when data is verified.
9. **[NEXT] Evidence-linked appeal/IDR packet compiler** — bind packet outputs to manifest/ledger digests; keep math immutable across narrative edits.
10. **[DONE] Final fold-in gate** — `scripts/fold_all_in.sh` + `scripts/run_all_checks.sh` (both passing).

## Run
```sh
TMPDIR=/data/user/0/ai.antigem/files/usr/tmp/opencode PYTHONDONTWRITEBYTECODE=1 sh scripts/fold_all_in.sh
TMPDIR=/data/user/0/ai.antigem/files/usr/tmp/opencode PYTHONDONTWRITEBYTECODE=1 sh scripts/run_all_checks.sh
```
