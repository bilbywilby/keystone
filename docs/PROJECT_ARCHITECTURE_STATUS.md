# Keystone Health — Project Architecture, Status, and Tracking

<!--
Purpose: Human-readable repo architecture + current status + remaining objectives + GitHub state tracking.
Use case: Maintainer/agent handoff; quick orientation before changing code.
Update when: major modules/scripts/gates are added or project state changes.
Evidence: commands shown in "Verification Evidence" section.
-->

## 1) Current Project Status (clean, evidence-backed)

- **Repo:** `bilbywilby/keystone` (local workspace: `Keystone Health`)
- **Branch:** `master` (clean working tree at time of this snapshot)
- **HEAD (snapshot):** `ee737ba` (this doc added at `eb48010`) (`test: add adversarial mutation cases for unknowns ledger JSONL`)
- **Remote:** `origin https://github.com/bilbywilby/keystone.git` (fetch/push)
- **Platform/runtime:** Python stdlib-only core/tools; no network in core audit tools; no new deps.
- **Gates:** `PYTHONDONTWRITEBYTECODE=1 sh scripts/run_all_checks.sh` => `ALL CHECKS PASSED` (local)
- **Tests:** `python3 -m unittest discover -s Health/tests -p "test_*.py"` passing (includes wildcard/adversarial suites).

### What is real now
- **Audit engine (stdlib):** fixture validation, fixture runner, manifests, leak guards, pack diff verifiers, denial-sim, appeal/IDR packet helpers, wilds scaffold.
- **Unknowns ledger (fail-closed):** `UNVERIFIED_CONTRACT_TERM` JSONL schema + validator + VoB patch applier + VoB prompt generator/synth + compaction/gate helpers.
- **Wildcard modules (DR/RP/IDR):** differential replay, AST rule pruner, IDR evidence-linked packet compiler.
- **Safety/gates:** PII/salt canary wired into `fold_all_in.sh`; manifest refresh/check flow; fixture validation; CI workflow for manifest/tests.

---

## 2) Repository Architecture (complete map)

```mermaid
flowchart TD
    A[Repo Root] --> B[Health/]
    A --> C[scripts/]
    A --> D[docs/]
    A --> E[app/]
    A --> F[.github/workflows/]
    A --> G[MANIFEST.sha256 / LICENSE / README / START_HERE]

    B --> B1[src/  (stdlib engine + wildcards)]
    B --> B2[tests/ (unittest suites)]
    B --> B3[fixtures/ (audit + denial-sim + packs)]
    B --> B4[resources/ (JSON/MD references)]
    B --> B5[packets/ (generated packet artifacts)]
    B --> B6[docs/ (engine CLI/notes)]
    B --> B7[benchmarks/]

    D --> D1[wiki/]
    D --> D2[scaffold_steps/]
    D --> D3[PROJECT_ARCHITECTURE_STATUS.md]

    C --> C1[validation + manifest + gates]
    C --> C2[demo/fold-in/release helpers]
    C --> C3[unknowns/replay/canary scripts]
```

### Key directories

| Path | Purpose | Notes |
|---|---|---|
| `Health/src/` | Core stdlib modules (audit engine, validators, unknowns ledger, wildcards) | No network; fail-closed; int cents / Decimal where applicable |
| `Health/tests/` | `unittest` suites (`test_*.py`) | Run via discover; includes adversarial/wildcard tests |
| `Health/fixtures/` | Claim fixtures, denial-sim fixtures, manifest, synthetic packs | JSON strict; manifest-gated |
| `Health/resources/` | Reference JSON/MD (rules, checklists, templates, VoB checklist) | No secrets/PHI |
| `Health/packets/` | Sample/generated appeal/IDR packet artifacts | Evidence-linked outputs should be deterministic |
| `scripts/` | Operator/maintainer scripts (gates, checks, demo, refresh, canary) | Prefer stdlib Python + POSIX sh; fail-closed |
| `docs/` | Human docs/wiki source/scaffold/status | Markdown source of truth for handoff |
| `app/` | Offline local UI (HTML/JS) | File:// safe; no backend required |
| `.github/workflows/` | CI gates (read-only) | No populate/sync in CI |

---

## 3) Module Architecture (engine + wildcards)

```mermaid
flowchart LR
    subgraph Inputs
      FJ[Audit fixtures JSON]
      DS[Denial-sim fixtures]
      PK[Rate/pack manifests]
      UL[unknowns_ledger.jsonl]
      UP[unknowns_patches.jsonl]
      EV[Evidence files]
    end

    subgraph Core_Validation
      VAJ[validate_audit_json.py]
      VFIX[validate_claim_fixtures.py / schema checks]
      FM[fixtures_manifest_tool.py]
      PV[verify_pack_diff.py / verify_mpfs_gpci_ncci_pack_diff.py]
    end

    subgraph Unknowns_Ledger
      ULIB[unknowns_ledger.py\nmake/validate/append/load/compact/gate]
      UVAL[scripts/validate_unknowns_jsonl.py]
      UPATCH[unknowns_ledger_patch.py + apply_unknowns_patches.py]
      VOBS[vob_prompt_synth.py / vob_prompt_generator.py]
    end

    subgraph Wildcards
      DR[differential_replay.py\nDR-01..05]
      DRJ[scripts/replay_pa_audit_deltas.py]
      RP[ast_rule_pruner.py\nRP-01..05]
      IDR[idr_compiler.py\nIDR-01..05]
    end

    subgraph Gates
      CAN[pii_salt_canary.py]
      FOLD[scripts/fold_all_in.sh]
      ALL[scripts/run_all_checks.sh]
      CI[fixtures_manifest_gate.yml]
    end

    FJ --> VAJ --> FM
    FJ --> VFIX
    DS --> VFIX
    PK --> PV
    UL --> ULIB --> UVAL
    UL --> UPATCH --> VOBS
    UP --> UPATCH
    ULIB --> IDR
    EV --> IDR
    DR --> FOLD
    CAN --> FOLD
    VAJ --> FOLD
    FM --> FOLD
    ALL --> CI
    FOLD --> ALL
```

---

## 4) Unknowns Ledger Lifecycle (fail-closed)

```mermaid
stateDiagram-v2
    [*] --> OPEN: make_blocker() / append_jsonl()
    OPEN --> VERIFIED_BY_VOB: apply_patches() with valid CAS + evidence
    OPEN --> DOCUMENT_INGESTED: apply_patches() with valid CAS + evidence
    OPEN --> WAIVED_WITH_NOTE: apply_patches() with waiver_reason_code
    OPEN --> BLOCKED_EXPORT: unresolved HARD_BLOCK gate
    VERIFIED_BY_VOB --> EXPORT_ELIGIBLE
    DOCUMENT_INGESTED --> EXPORT_ELIGIBLE
    WAIVED_WITH_NOTE --> EXPORT_ELIGIBLE
    BLOCKED_EXPORT --> OPEN: missing/invalid evidence or no patch
```

### Unknowns ledger rules (enforced)
- **No silent zeroing:** `estimated_exposure_cents == 0` rejected for OPEN `EOC/SBC/FORMULARY/YTD_ACCUMULATOR`.
- **Deterministic IDs:** blocker `BLK-<16HEX>` from canonical key; patch `PAT-<16HEX>` from canonical payload.
- **Fail-closed I/O:** `append_jsonl/load_jsonl/load_patches_jsonl/apply_patches` validate records.
- **CAS:** patch must match target blocker id/claim token/manifest/from_status/vob key.
- **PII-free:** only `tok_*` claim tokens / hashes / IDs; no raw SSN/name/DOB.

---

## 5) CI / Gate Pipeline

```mermaid
flowchart TD
    A[Developer change] --> B[refresh_manifest.sh (when guarded files change)]
    B --> C[validate_all_fixtures.sh]
    C --> D[fixtures_manifest_tool.py verify]
    D --> E[unit tests discover Health/tests]
    E --> F[pii_salt_canary.py]
    F --> G[fold_all_in.sh]
    G --> H[run_all_checks.sh]
    H --> I[GitHub Actions: fixtures_manifest_gate.yml]
    I --> J[Push to master]
```

### Gate commands (local)

```sh
# Full local gate
TMPDIR=/data/user/0/ai.antigem/files/usr/tmp/opencode PYTHONDONTWRITEBYTECODE=1 sh scripts/run_all_checks.sh

# Fold-in maintainer gate
TMPDIR=/data/user/0/ai.antigem/files/usr/tmp/opencode PYTHONDONTWRITEBYTECODE=1 sh scripts/fold_all_in.sh

# Targeted unknowns ledger tests
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="Health:Health/src" python3 -m unittest Health.tests.test_unknowns_ledger_jsonl -v
```

---

## 6) Script Inventory (operator-facing)

| Script | Purpose | Safety/contract |
|---|---|---|
| `scripts/run_all_checks.sh` | Main local CI-style gate | stdlib/unittest; read-only checks |
| `scripts/fold_all_in.sh` | Maintainer fold-in sequence | includes PII/salt canary before manifest checks |
| `scripts/validate_all_fixtures.sh` | Validate fixture JSONs (audit/raw/denial-sim) | fail-closed; accepts known shapes |
| `scripts/refresh_manifest.sh` | Refresh curated `MANIFEST.sha256` for guarded files | local maintainer action; not CI populate |
| `scripts/check_action_pins.sh` | Ensure workflow action refs pinned | CI hygiene |
| `scripts/verify_manifest_gate.sh` | Manifest gate helper | read-only verify |
| `scripts/verify_pack_diff.py` | Generic pack diff verifier | manifest-gated, fail-closed |
| `scripts/verify_mpfs_gpci_ncci_pack_diff.py` | MPFS/GPCI/NCCI PTP verifier | separate contract from generic verifier |
| `scripts/validate_unknowns_jsonl.py` | Validate unknowns ledger JSONL; optional hard-block gate | exit 0 ok / 1 gate fail / 2 input error |
| `scripts/apply_unknowns_patches.py` | Apply VoB patches to ledger (materialized output) | CAS + validation + optional evidence allowlist |
| `scripts/replay_pa_audit_deltas.py` | Replay expected FMV/GPCI/NCCI deltas | JSONL, Decimal/int fail-closed |
| `scripts/pii_salt_canary.py` | PII leak scan + optional salt permission checks | fail-closed; skips missing default salt unless required |
| `scripts/wilds_demo.sh` | Demo wilds/ledger modules | stdlib-only, no PHI |
| `scripts/open_app.sh` | Open offline app | local UX helper |

---

## 7) Realistic GitHub State Tracking

> This section is a maintainer snapshot (repo-local evidence + known GitHub facts). Update after pushes/releases.

### Tracked state (verified locally)
- **HEAD (snapshot):** `ee737ba` (this doc added at `eb48010`)
- **Branch:** `master`
- **Working tree:** clean
- **Remote:** `origin https://github.com/bilbywilby/keystone.git`
- **Latest pushed commits (recent):**
  - `ee737ba` test: add adversarial mutation cases for unknowns ledger JSONL
  - `d5165b0` feat: add VoB prompt generator for unknowns ledger blockers
  - `13b155b` feat: add unknowns-ledger gate, compaction, and VoB prompt synthesis
  - `05ba795` feat: add IDR evidence-linked packet compiler (IDR-01..05)
  - `463cebb` feat: add differential replay and AST rule pruner wildcards (DR/RP)
  - `385b587` feat: add UNVERIFIED_CONTRACT_TERM VoB patch schema and applier
  - `c60cb96` feat: add PII/salt canary and wire into fold-all-in

### GitHub-side state (to confirm in UI/API)
| Item | Expected / Last known | Status | Action |
|---|---|---|---|
| Default branch | `master` | assumed | confirm in GitHub settings |
| Actions workflow | `.github/workflows/fixtures_manifest_gate.yml` | present in repo | confirm latest run green on `ee737ba` |
| Wiki tab | separate `keystone.wiki.git` | not published in this session | initialize wiki repo + configure `WIKI_DEPLOY_KEY` if desired |
| Release/tags | none tracked in this snapshot | unknown | tag after a stable milestone if needed |
| Branch protection | unknown | unknown | enable required checks on `master` (recommended) |
| Issues/PRs | not managed from this session | unknown | use GitHub UI/API for live counts |

### Recommended GitHub tracking checklist
- [ ] Confirm Actions run green for `ee737ba`.
- [ ] Enable branch protection on `master` (require manifest gate / checks).
- [ ] Publish wiki from `docs/wiki/` once `keystone.wiki.git` + deploy key are configured.
- [ ] Create milestone/tag for "Unknowns Ledger + Wildcards (DR/RP/IDR)" baseline.
- [ ] Add issue labels: `audit-engine`, `unknowns-ledger`, `fixtures`, `security-gate`, `docs`.

---

## 8) Remaining Objectives (realistic)

### P0 (high integrity / next)
- [ ] Add a small CLI/wrapper to generate VoB prompt sheets from a ledger + `vob_checklist_en_es.json` (JSON/MD output).
- [ ] Add fixture-driven tests for `apply_unknowns_patches.py` CLI (end-to-end JSONL in/out + fail-on-hard-block).
- [ ] Add denial-code + blocker co-occurrence matrix (with k-anonymity suppression rule for any aggregate output).
- [ ] Add explicit "appeal/IDR export gate" helper that checks unknowns ledger + patch evidence before packet compile/export.

### P1 (workflow leverage)
- [ ] Expand pack-diff quarantine ledger to real RA1-RA9 GPCI/MPFS/NCCI promotion workflow (when real packs land).
- [ ] Add exposure-interval bounds model (`min_cents`, `max_cents|null`) with strict no-guessing rules.
- [ ] Add atomic compaction CLI (`scripts/compact_unknowns_ledger.py`) and rotation policy.

### P2 (ecosystem / UX)
- [ ] Cross-repo schema/manifest parity checks (only when other repos are available in workspace).
- [ ] Bilingual low-vision triage cards (48dp+/large type) in app for "Top 3 blockers / Top 3 variances".
- [ ] Publish wiki and keep `docs/wiki/` synced.

### Blocked / external
- [ ] GitHub Wiki tab publication (needs wiki repo init + `WIKI_DEPLOY_KEY`).
- [ ] Real statutory/rate pack ingestion (needs authoritative external data files).
- [ ] Any HUD/bundle attestation/loopback service hardening (no such service in this repo today).

---

## 9) Verification Evidence (snapshot)

```text
$ git rev-parse --short HEAD
ee737ba

$ git status --short
(clean)

$ PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="Health:Health/src" python3 -m unittest discover -s Health/tests -p "test_*.py"
Ran 178 tests ... OK

$ TMPDIR=/data/user/0/ai.antigem/files/usr/tmp/opencode PYTHONDONTWRITEBYTECODE=1 sh scripts/run_all_checks.sh
ALL CHECKS PASSED
```

---

## 10) Upgrade Notes (this doc pass)

- Added a single architecture/status source of truth with Mermaid diagrams.
- Clarified real module boundaries, gate flow, unknowns-ledger lifecycle, and remaining objectives.
- Added realistic GitHub tracking checklist (local-verified vs. UI/API-confirmed items).
- No runtime behavior changes to audit logic in this doc pass.
