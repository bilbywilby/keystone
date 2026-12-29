# Material 3 Wildcard Add-ons (Keystone Health Master)

**Scope:** 10 high-impact add-ons for the Keystone Health public information + research audit app (Pennsylvania health insurance patients).  
**UI target:** Kotlin + Material 3 (FOSS).  
**Master leverage:** This spec maps each add-on to existing Keystone Health master artifacts (`Health/src` schema/audit/CLI, `Health/fixtures`, `Health/resources`, `templates/`, `scripts/`, hash/manifest gates, and `app/` offline surfaces).

> Safety/scope: public information and audit-quality workflows only. Not legal or medical advice. Never store or export raw PII; use the existing HMAC-SHA256 pseudonymization pattern before persistence/export.

## Design principles (M3)
- **Trust first:** show evidence, rule version, and hash/integrity status next to every flagged result.
- **Calm clarity:** plain-language summaries first, legal/statutory detail on demand.
- **Accessible by default:** dynamic color, large type, high contrast, reduce motion, touch targets >= 48dp.
- **Offline-safe:** all core flows work from local data/fixtures; no network required.
- **Deterministic:** same input + same rules version => same audit output.

## Master artifacts to reuse
| Master artifact | Reuse |
|---|---|
| `Health/src/schema.py` / validation | Intake contract, field validation, cents-only money checks |
| `Health/src/*audit*` / rule checks | Statute findings (SOL, FDCPA/FCEUA track, NSA, 501(r), MPFS/pricing heuristics) |
| `Health/src/plain_english_summary.py` | Human-readable summaries for cards/sheets |
| `Health/src/validate_audit_json.py` | Import/export validation gate |
| `Health/fixtures/*` | Demo data, golden tests, onboarding examples |
| `templates/` + packet renderers | Dispute/appeal packet generation (A-D / appeal-IDR) |
| `scripts/*manifest*`, `MANIFEST.sha256` | Integrity badges, evidence verification |
| `wildcards/evidence_chain.py`, `wildcards/bundle_attest.py` | Hash-chain / attestation concepts for evidence vault |
| `docs/compliance_matrix.json` | Rule/source metadata for citation sheet |

---

## 1) Forensic Timeline Rail (SOL-aware)
- **What it adds:** A chronological rail of service, EOB, denial, appeal, notice, moratorium, and SOL deadline events per claim.
- **Leverages master:** Claim date fields, SOL accrual math, 501(r) moratorium timing, audit findings.
- **M3 components:** `LazyColumn` timeline + `ElevatedCard` milestones, `AssistChip` status (Filed/Denied/Time-barred/Action needed), `BadgedBox` risk count, `DatePickerDialog` for "what-if" date correction, `SegmentedButton` (Timeline/Table), `TopAppBar`.
- **Key states:** loading, empty (no dates), warning (missing date), urgent (deadline < 30 days), time-barred.
- **Data contract:** `ClaimEvent{id, type, date, source, confidence, relatedFindingId}`; computed `Deadline{label, dueDate, status, ruleId}`.
- **Privacy/integrity:** dates only; no PII. Show rule version used for SOL calculation.
- **Acceptance:** changing a date recalculates deadlines deterministically; missing dates render explicit "unknown" state.

## 2) Audit Command Center Dashboard
- **What it adds:** A home dashboard summarizing flagged violations, severity, and next actions across imported claims.
- **Leverages master:** Audit engine output, plain-English summary, fixture/demo cases.
- **M3 components:** `DockedSearchBar`, `FilterChip` row (statute, severity, claim), `ElevatedCard` metric grid, `LinearProgressIndicator` (review completion), `ModalBottomSheet` for finding details, `NavigationBar`/`NavigationRail` (adaptive).
- **Key states:** empty/import prompt, scanning, results, error (invalid JSON).
- **Data contract:** `AuditSummary{claimIdHash, totalFlags, highSeverity, statutes[], nextAction}`; `Finding{id, statute, severity, evidence[], templateId}`.
- **Privacy/integrity:** display pseudonymized claim IDs only.
- **Acceptance:** filters are composable; tapping a metric drills to the exact filtered finding list.

## 3) PII Redaction Studio (Intake Gate)
- **What it adds:** A pre-ingest screen that detects PII fields, pseudonymizes them, and shows a redacted preview before save/export.
- **Leverages master:** Intake schema, HMAC-SHA256 pseudonymization pattern, validator.
- **M3 components:** two-pane `OutlinedCard` (Original detected / Redacted), `Switch` per field type (name, SSN, MRN, DOB, address, member ID), `FilledTonalButton` "Scrub & validate", `AlertDialog` confirm, `Snackbar` undo, supporting/error text on `TextField`.
- **Key states:** detected, scrubbed, validation-failed, saved.
- **Data contract:** `PiiField{path, type, rawPresent, pseudonymizedValue, saltScoped}`; `RedactionReport{fieldsFound, fieldsScrubbed, blocked}`.
- **Privacy/integrity:** raw PII never written to disk/logs; export blocked until scrub/confirm passes.
- **Acceptance:** exported JSON contains no raw PII keys/values from configured PII paths; validator passes.

## 4) Statute Citation Sheet ("Why this was flagged")
- **What it adds:** Explainable detail for every flag: evidence, plain-language meaning, statute/rule, and next step.
- **Leverages master:** Rule metadata, compliance matrix, templates, plain-English summary.
- **M3 components:** `ModalBottomSheet` (partial/expanded), `ListItem` evidence rows, `SuggestionChip` (Open template / Copy citation), `IconButton` (copy/share), `Text` with M3 typography scale, expandable "Legal detail" section.
- **Key states:** found, missing metadata (show safe fallback), copied.
- **Data contract:** `Citation{ruleId, statute, title, plainSummary, evidencePaths[], sourceRef, templateId, version}`.
- **Privacy/integrity:** source refs are public/regulatory references; no user PII in copied text.
- **Acceptance:** every engine flag maps to a citation card or an explicit "rule metadata unavailable" card.

## 5) Dispute Packet Builder Wizard
- **What it adds:** Guided assembly of a dispute/appeal packet from findings + evidence + template.
- **Leverages master:** Templates A-D, appeal/IDR packet renderer, atomic IO, fixture examples.
- **M3 components:** step wizard (`TopAppBar` + `LinearProgressIndicator`), `RadioButton` template picker, `Checkbox` evidence list, `TextField` user-supplied non-PII notes, `ExtendedFloatingActionButton` "Build packet", preview `Card`.
- **Key states:** incomplete, ready, rendering, rendered, export error.
- **Data contract:** `PacketRequest{claimIdHash, templateId, findingIds[], evidenceIds[], notes}`; `PacketResult{path, hash, bytes, createdAt}`.
- **Privacy/integrity:** packet includes only pseudonymized IDs and user-approved fields; hash recorded.
- **Acceptance:** generated packet is deterministic for same inputs; output passes validation/manifest checks.

## 6) Cost Variance Explorer (Billed/Allowed/Paid)
- **What it adds:** Visual comparison of billed/allowed/paid amounts and MPFS/pricing heuristic variance.
- **Leverages master:** Cents-only money fields, pricing heuristics, anomaly/variance checks.
- **M3 components:** `SegmentedButton` (Chart/Table), `ElevatedCard` comparison bars, `RangeSlider` variance threshold, `Tooltip`/supporting text for formulas, `DataTable`/list rows, semantic color roles (`error`, `tertiary`, `primary`).
- **Key states:** no amounts, normal, variance flagged, invalid money data.
- **Data contract:** `MoneyLine{label, cents, source}`; `Variance{expectedCents, actualCents, deltaCents, pct, ruleId}`.
- **Privacy/integrity:** integer cents only; no float money; show calculation inputs.
- **Acceptance:** `paid <= allowed <= billed` violations are surfaced as blocking integrity errors (not silent).

## 7) Provider/Insurer Pattern Ledger (Pseudonymized)
- **What it adds:** Aggregated view of repeated flags by pseudonymized provider/insurer/entity across claims.
- **Leverages master:** Joinable HMAC IDs, audit outputs, hash-chained records.
- **M3 components:** `DockedSearchBar`, `ListItem` ledger rows with `BadgedBox` counts, `FilterChip` (statute, period, severity), `MediumTopAppBar` (collapsing), `PullToRefreshBox`.
- **Key states:** empty, aggregated, filtered-empty.
- **Data contract:** `EntityPattern{entityHash, role, claimCount, flagCount, topStatutes[], firstSeen, lastSeen}`.
- **Privacy/integrity:** no names/addresses; only salted HMAC IDs and aggregates.
- **Acceptance:** same entity hash groups consistently across imports; no raw identifiers displayed.

## 8) Evidence Vault with Integrity Badges
- **What it adds:** Local evidence/document vault showing hash, chain status, and audit-run linkage.
- **Leverages master:** `MANIFEST.sha256`, manifest gate, `wildcards/evidence_chain.py`/bundle attestation concepts.
- **M3 components:** grid/list of `OutlinedCard` artifacts, status `Icon` + `AssistChip` (Verified/Broken/Missing), `FloatingActionButton` import, `SwipeToDismiss` with `Snackbar` undo, `AlertDialog` hash details.
- **Key states:** verified, mismatch, missing, importing.
- **Data contract:** `EvidenceArtifact{id, filename, sha256, bytes, createdAt, source, chainPrev, chainOk}`.
- **Privacy/integrity:** store hashes/metadata; redact PII before artifact ingestion.
- **Acceptance:** tampered file produces a visible broken-chain/mismatch state; verification is deterministic.

## 9) Appeal Deadline Copilot
- **What it adds:** Action-oriented countdown and checklist for appeal/SOL/501(r) windows.
- **Leverages master:** SOL engine, notice/moratorium rules, template recommendations.
- **M3 components:** `ElevatedCard` countdown with `CircularProgressIndicator`, `AssistChip` action queue, urgent `Banner`, `DatePickerDialog`/`DateInput`, `Checkbox` task list, notification copy text.
- **Key states:** on-track, due-soon, overdue/time-barred, unknown-date.
- **Data contract:** `DeadlineTask{id, label, dueDate, priority, ruleId, templateId, done}`.
- **Privacy/integrity:** local-only reminders; no external telemetry.
- **Acceptance:** deadlines recompute from rule engine inputs; overdue state is explicit and cannot be dismissed silently.

## 10) Calm Audit Mode (Accessibility + Plain Language)
- **What it adds:** A trust/accessibility control panel and plain-language reading mode for all audit screens.
- **Leverages master:** Plain-English summaries, rule citations, report outputs.
- **M3 components:** `ListItem` settings with `Switch` (Plain language, High contrast, Large text, Reduce motion, Show legal detail), `Slider` text scale preview, dynamic color/theme preview (`MaterialTheme` color roles), adaptive `NavigationRail` (tablet) / `NavigationBar` (phone), `ModalBottomSheet` for quick toggles.
- **Key states:** default, calm mode, high-contrast, large-type.
- **Data contract:** `AccessibilityPrefs{plainLanguage, highContrast, textScale, reduceMotion, showLegalDetail, dynamicColor}` (local DataStore).
- **Privacy/integrity:** preferences stored locally only.
- **Acceptance:** all screens remain usable at large text scale; critical status uses text+icon+color (not color alone).

---

## Cross-cutting implementation notes (Kotlin/M3)
- **Architecture:** MVVM + unidirectional data flow; `ViewModel` exposes `StateFlow<UiState>`.
- **Modules:** `core-model` (schema/contracts), `core-audit` (rules/engine bridge), `core-redaction` (PII/HMAC), `feature-*` screens, `core-ui` (M3 theme/components).
- **Bridge to master:** consume engine JSON outputs as a stable contract; validate with the same schema rules before render.
- **Testing:** unit tests for SOL/variance/redaction mappers; snapshot/golden tests for key M3 screens; fixture-driven UI tests using `Health/fixtures`.
- **FOSS hygiene:** keep dependencies minimal, pin versions, prefer reproducible builds, no trackers/telemetry.

## Suggested build order
1. **#3 PII Redaction Studio** (safety gate)
2. **#2 Audit Command Center** + **#4 Citation Sheet** (core value loop)
3. **#1 Timeline Rail** + **#9 Deadline Copilot** (deadline decisions)
4. **#6 Cost Variance Explorer** + **#5 Packet Builder** (evidence-to-action)
5. **#8 Evidence Vault** + **#7 Pattern Ledger** (trust/research)
6. **#10 Calm Audit Mode** (polish and accessibility across all screens)

## Definition of done (per add-on)
- M3 screen implemented with light/dark + dynamic color.
- Handles empty/error/loading/invalid-data states.
- No raw PII persisted/exported; redaction path tested.
- Deterministic output for fixture inputs.
- Accessibility pass: TalkBack labels, contrast, large text, no color-only meaning.
- Docs updated with screenshot + data contract.
