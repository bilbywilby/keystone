# Wildcards API (wc01–wc10 + integrations)

Stable JSON-in/JSON-out facade for Keystone wildcard modules (stdlib-only, deterministic).

## Quickstart (human)
```sh
# Discover actions (search + plain-language labels)
python3 -m wildcards.wc_api --list-actions --search direct_pay --format text
python3 -m wildcards.wc_api --list-actions --describe --lang es --search gfe --format text

# Run an action (JSON output by default)
python3 -m wildcards.wc_api --action direct_pay_benchmark --input payload.json

# Human-readable summary
python3 -m wildcards.wc_api --action cash_price_benchmark_gate --input payload.json --format text
```

## One-command direct-pay autopilot
```sh
# Bill + optional MRF/GFE/benchmark/crosswalk -> dispute packet + counter-offer letter
python3 scripts/direct_pay_autopilot.py \
  --bill-json bill.json \
  --mrf-json hospital_mrf.json \
  --gfe-json gfe.json \
  --out-dir out/case1

# Stdin also supported for JSON inputs (use '-' instead of a file path)
cat bill.json | python3 scripts/direct_pay_autopilot.py --bill-json - --out-dir out/case1

# Human-readable run summary
python3 scripts/direct_pay_autopilot.py --bill-json bill.json --out-dir out/case1 --summary-format text

# Atomic/locked wrapper (writes MANIFEST.sha256, promotes only after verify)
python3 scripts/run_direct_pay_autopilot.py --bill-json bill.json --out-dir out/case1
```

## CLI
```sh
sh scripts/wc_api.sh --action <action> --input payload.json
echo '{"value":"12.34"}' | sh scripts/wc_api.sh --action to_cents
python3 -m wildcards.wc_api --action gfe_ppdr_eligibility --input payload.json --format text  # human summary
make wc-api ACTION=wc10_replay
```

## New direct-pay integration actions
- `bill_intake` / `bill_intake_csv` — normalize bill lines/CSV into canonical `code/billed_cents`.
- `mrf_index_build` / `mrf_index_lookup` — build/lookup local MRF benchmark index (SHA-256 provenance).
- `ppdr_packet_build` — GFE-vs-final-bill PPDR triage packet.
- `itemized_demand` — bilingual itemized-bill/records demand letter (`lang: en|es`).
- `relief_triage` — cash-price/501(r)/charity/collections routing.
- `collections_defense_kit` — hash-chained collections timeline + validation letter.
- `cohort_audit` / `cohort_audit_csv` — provider/code spread audit.
- `packet_verify_manifest` — verify `MANIFEST.sha256` (+ packet hash if present).
- `case_workspace_init` — safe case folder layout.
- `outcome_library_aggregate` — de-identified k-anonymity aggregate (min_k).

## Core actions
| Action | Payload (key fields) | Result |
|---|---|---|
| `wc01_fee_diff` | `previous[]`, `current[]` (`code,rate_cents,ptp_flag`) | added/removed/changed deltas |
| `wc02_reconcile` | `lines[]` (`cpt,billed_cents,allowed_cents,adjustment_code,vob_status`) | graph + conflicts |
| `wc03_clock` | `service_date`, `as_of`, optional `toll_days`,`appeal_window_days`,`pa_sol_years` | due dates / expiry |
| `wc04_ocr_quarantine` | `text`, `dpi`, `rotation_deg` | quarantine reasons + sanitized text |
| `wc05_scrub` | `records[]`, `salt` (string/bytes list), optional `sensitive_keys`,`min_cohort_k` | scrubbed records + k-anonymity |
| `wc06_oon` | `billed_cents,qpa_cents,plan_paid_cents`, optional `sb1071_cap_cents`,`has_act252_disclosure` | disputable delta |
| `wc07_fap` | `household_income_cents,fpl_threshold_cents,eca_complete` | eligibility/hold |
| `wc08_chain_build` | `entries[]`, optional `prev_hash` | hash chain |
| `wc08_chain_verify` | `chain[]`,`entries[]`, optional `genesis` | `{ok}` |
| `wc09_gatekeeper` | `text`,`cohort_size`, optional `min_k` | pass/fail + hits |
| `wc10_replay` | optional `salt` | golden replay booleans |
| `pipeline_export` | `out_dir`, optional `salt` | manifest path |
| `to_cents` | `value` | integer cents |

## Integrated wildcard actions
| Action | Purpose |
|---|---|
| `golden_drift_sentinel` | Run vectors through API and return expected-vs-actual diffs/hashes. |
| `packet_preflight` | Fail-closed preflight (wc02/wc03/wc06/wc09 + packet request). |
| `dispute_packet_build` | Build packet; `preflight=true` blocks unsafe draft before render. |
| `pii_safe_export` | Redact record, write proof/report/manifest to `out_dir` (fail closed). |
| `deadline_evidence_binder` | Bind deadlines to required evidence and missing-proof risk. |
| `fee_pack_impact` | Before/after fee-pack delta impact for claim lines. |
| `ocr_handoff_queue` | Quarantine + redact OCR snippets into review queue. |
| `appeal_language_lint` | Gatekeeper + citation/readability lint with safe rewrite hint. |
| `pattern_risk_alerts` | Repeat-pattern/high-severity alerts from pseudonymized records. |
| `evidence_audit_trail` | Append/verify hash checkpoints and evidence receipts. |
| `case_replay_pack` | Build replay+vector+summary+manifest bundle in `out_dir`. |
| `fixture_rule_drift_matrix` | Expected-vs-actual drift matrix by action/field/hash. |
| `preflight_policy` | Configurable block/warn policy over preflight. |
| `redaction_proof_verify` | Verify export bundle hashes and PII-leak scan. |
| `evidence_completeness_scorecard` | Urgency x missing evidence x integrity scorecard. |
| `oon_dispute_explainer` | Cents-exact plain-language OON delta explainer. |
| `tolling_scenario_simulator` | Side-by-side tolling/anchor scenarios. |
| `fee_pack_regression_guard` | Fee-pack delta impact summary across cases. |
| `bilingual_appeal_pack` | EN/ES templates + citation/lint safety pack. |
| `audit_trail_timeline_merge` | Merge claim timeline with evidence checkpoints. |
| `wildcard_contract_snapshot` | Deterministic CI contract snapshot. |
| `disclosure_preflight` | Fail-closed PII/k-anonymity/wording preflight for exports. |
| `statute_window_delta` | Deterministic statute/appeal window delta (date math only). |
| `pack_diff_oracle` | Deterministic diff of fee/rate pack rows (cents/decimal-safe deltas). |
| `reconciliation_graph` | Line-level claim/EOB conservation reconciliation graph. |
| `tolling_scenario_matrix` | Compare window outcomes across tolling scenarios. |
| `table_span_normalizer` | Normalize HTML tables with rowspan/colspan into rectangular grids. |
| `appeal_packet_compiler` | Deterministic appeal packet compiler with exhibit hash checks. |
| `release_bundle_gate` | Verify manifest digests for release/evidence bundle. |

## Self-pay / MRF / GFE / dispute actions (deterministic, stdlib-only)
| Action | Purpose / key payload |
|---|---|
| `mrf_variance_engine` | Compare billed lines vs MRF/reference rows; flags over-band variance (cents). `billed_lines[]`, `reference_rows[]`, optional band. |
| `gfe_drift_engine` | GFE-vs-actual drift + PPDR threshold/120-day window signal. `gfe_lines[]`, `actual_lines[]`, `gfe_date/bill_date/as_of`. |
| `cash_settlement_ladder` | Deterministic counter-offer ladder (Medicare/FMV/MRF/cash anchors). `billed_cents`, anchor cents, `prompt_pay_discount_pct`. |
| `self_pay_dispute_engine` | Composer: MRF variance + GFE drift + cash ladder (+ optional MRF/provenance ingestion guards, + optional GFE PPDR eligibility). `billed_lines/reference_rows/mrf_rows/provenance_records/gfe_lines/actual_lines/claim_lines/gfe_items/...` |
| `mrf_provenance_guard` | Quarantine stale/zeroed/unit-mismatched/missing-hash MRF rows before citation. `rows[]`, `as_of`, `max_age_days`. |
| `gfe_ppdr_eligibility` | Per-provider 45 CFR 149.620 PPDR eligibility (>= $400/40000¢ threshold + 120-day filing window; no cross-provider pooling). `claim_lines[]`, `gfe_items[]`, `initial_bill_date/evaluation_date`. |
| `split_bill_reconciler` | Reconcile ancillary/ghost-provider split bills against convening-facility GFE; flags unquoted charges. `gfe_lines[]`, `invoices[]`. |
| `ncci_unbundling_engine` | Direct-bill NCCI PTP col1/col2 audit (indicator 0/1/9), 59/XE/XP/XS/XU modifier check, disputed cents. `lines[]`, `ptp_pairs[]`. |
| `section_501r_gate` | IRC 501(r) gate: 240-day post-discharge window, FAP-pending/ECA hold, AGB-excess flag. `hospital_tax_exempt_501c3`, dates, `eca_actions_taken`. |
| `provenance_poison_pill` | Provenance SHA-256 (hmac.compare_digest) + prompt/markup poison-pill quarantine. `records[]`. |
| `bilingual_counter_offer` | Deterministic EN/ES counter-offer + optional 15 U.S.C. §1692g / Reg F validation demand. `account_ref`, `provider_or_collector`, amounts. |
| `mrf_snapshot_indexer` | Index local MRF rows (provenance-guarded) by NPI+code+setting; returns accepted rows + quarantine. `rows[]`, `as_of`. |
| `state_rate_benchmark` | Flag billed lines over local state/area benchmark band (default 110%). `billed_lines[]`, `benchmark_rows[]`, `band_pct`. |
| `itemized_bill_gate_v2` | Fail-closed itemized-bill preflight (code/amount/DOS/NPI/units). `lines[]`. |
| `junk_fee_detector` | Heuristic junk/facility/supply/unclassified fee flags. `lines[]`. |
| `gfe_ppdr_autopack` | GFE drift + PPDR eligibility evidence pack. `gfe_lines/actual_lines/gfe_items/claim_lines` + dates. |
| `settlement_offer_planner` | Cash ladder + bilingual counter-offer letter. account/provider + billed/anchor cents. |
| `coverage_charity_router` | Route to 501(r) FAP hold/screening vs self-pay negotiation. `section_501r`, `fap_profile`. |
| `dispute_packet_autobuilder` | One-shot packet: itemized gate + junk + split-bill + self-pay dispute + escalation + SHA-256. case/lines/refs/gfe/mrf inputs. |
| `dispute_timeline_ledger` | Hash-chained local dispute event ledger. `case_id`, `events[]`, `prev_hash`. |
| `escalation_playbook` | Deterministic next-action router with evidence checklist. boolean signals (over_benchmark/ppdr_eligible/etc.). |
| `mrf_snapshot_index_file` | Load local MRF JSON/CSV file (fail-closed), hash provenance, quarantine bad rows, and index accepted rows. `path`, `format`, `as_of`. |
| `installment_plan_matrix` | Deterministic 0%-interest installment schedules (integer cents, remainder-safe). `balance_cents`, `months_options`, `min_monthly_cents`. |
| `collector_freeze_guard` | Collections/dunning handoff guard; emits written validation/dispute/hold next steps. `account_status`, `collector_contacted`, flags. |
| `reading_mode` | Accessibility-friendly short-line reading format. |
| `proof_bundle` | Verification bundle (manifest + contract snapshot) with attestation hash. |
| `contradiction_detector` | Finds claim/EOB mismatches (codes/dates/amounts) and math that does not add up. |
| `packet_export_gate` | Blocks export when packet is incomplete or privacy/disclosure checks fail. |
| `provenance_completeness_gate` | Blocks when unverified terms are missing reason keys or provenance details. |
| `telemetry_export_gate` | Blocks public export unless cohort size and privacy/disclosure checks pass. |
| `rule_effective_window` | Deterministic rule/citation effective-date window check. |
| `statutory_window` | Checks if a rule applies on a date and calculates the deadline. |
| `vob_term_partition` | Separates verified vs unverified VoB terms; flags missing citations/invalid cents. |
| `hmac_scrub` | Masks IDs with HMAC-SHA256 or removes small cohorts for privacy. |
| `dispute_letter_compose` | Builds a bilingual dispute letter from JSONL VoB terms; withholds final demand if anything is unverified. |
| `case_next_steps` | Plain-language EN/ES checklist of what to do next (informational, not legal advice). |
| `direct_pay_benchmark` | Compares billed lines to posted/state benchmark prices (supports dual ceiling: min of `posted_cash_cents`/`fmv_cents`/`benchmark_cents`); flags over-threshold lines (cents, fail-closed on missing source). |

**`direct_pay_benchmark` payload (common fields):**
```json
{
  "lines": [
    {"line_id":"1","code":"99213","billed_cents":25000,"benchmark_cents":12000},
    {"code":"80053","billed_cents":5000,"cash_cents":1800}
  ],
  "threshold_pct": 10,
  "benchmark_source": "hospital posted cash / MRF snapshot",
  "benchmark_date": "2026-01-15"
}
```
Accepted billed aliases: `billed_cents`, `charged_cents`, `amount_cents`, `charge_cents` (int cents or decimal string). Benchmark aliases: `benchmark_cents`, `cash_cents`, `median_cents`, `reference_cents`, `allowed_cents`, `posted_cash_cents`, `fmv_cents`.
| `direct_pay_dispute_draft` | Benchmark audit + fail-closed dispute-letter skeleton + next steps (informational). |
| `direct_pay_vs_oon_diff` | Side-by-side direct-pay benchmark vs OON/NSA exposure with offer tiers (informational). |
| `counter_offer_matrix` | Deterministic offer ladder from billed/posted/median/benchmark cents (informational). |
| `coding_overlay_check` | Local sanity checks for duplicate lines, missing codes, modifier-review hints (informational). |
| `dispute_preflight_gate` | Fail-closed preflight combining benchmark provenance + disclosure checks before compile. |
| `direct_pay_audit_pack` | One-call direct-pay audit: benchmark + coding sanity + preflight + next steps (informational). | (optional `shadow_lines`/`shadow_threshold_bps` add a shadow-EOB repricing block).
| `x12_claim_diff` | Diff 837P (submitted) vs 835 (remittance); flags silent downcoding, NCCI PTP/bundle denials, missing 25/59 modifiers; can append flags to hash-chained JSONL ledger. |
| `x12_835_837_diff` | Strict X12 837P vs 835 SVC diff; flags silent downcoding, unbundled NCCI PTP denials, missing 25/59 overrides, missing/extra lines. |
| `statutory_crossref` | Lookup CARC/RARC/CPT codes -> exact federal/PA statutory hooks (NSA, FDCPA/Reg F, IRS 501(r), PA acts). |
| `mrf_delta_tracker` | Diff hospital MRF snapshots vs MPFS/FMV baseline per CPT/ZIP; surface cash-vs-negotiated anomalies. |
| `adversarial_billing_fuzzer` | Seeded PA RA1-RA9 / 67-county edge-case EOB generator for CI hardening. |
| `statutory_deadline_engine` | Hard statutory clocks (FDCPA 30d, NSA negotiation/IDR, PA 4y SOL) from exact dates or JSONL ledger. |
| `cash_rate_snapshot_diff` | Compare billed lines to a posted-cash snapshot (hash/provenance, over-threshold flags). |
| `reference_ceiling` | Lowest defensible ceiling from posted-cash/state-median/Medicare reference packs (informational). |
| `itemized_bill_completeness` | Fail-closed missing-field check before dispute compile. |
| `itemized_bill_gate` | Fail-closed gate: blocks dispute compile until itemized; emits demand/hold template. |
| `counter_offer_outcome_simulator` | Deterministic pay/offer worksheet in cents (informational). |
| `fap_eligibility_preflight` | Evidence-only financial assistance/charity-care checklist (informational). |
| `facility_fee_anomaly` | Flags duplicate/misc/facility-fee anomalies for review. |
| `dispute_timeline_packet` | Neutral timeline from ledger/dispute events. |
| `advocate_handoff_summary` | Privacy-safe handoff summary (no raw PII). |
| `duplicate_line_detector` | Deterministic duplicate/overlap and suspicious-units detector for itemized lines (informational). |
| `episode_rollup` | Deterministic split-bill episode/provider rollup totals (integer cents, informational). |
| `pa_fap_escalation` | 2026 FPL/FAP preflight (48 states/DC, versioned) + PA/CMS escalation routing (informational; verify). |
| `shadow_eob_reprice` | Deterministic multi-benchmark repricing cascade (integer cents/bps, fail-closed). |

## Bridge actions (existing Keystone modules)
`bridge_pii_redact`, `bridge_sol_clock`, `bridge_timeline`, `bridge_cost_variance`, `bridge_deadline_copilot`, `bridge_evidence_integrity`, `bridge_evidence_chain`.

## Discovery
```bash
python3 -m wildcards.wc_api --list-actions
python3 -m wildcards.wc_api --list-actions --describe --lang en
python3 -m wildcards.wc_api --list-actions --describe --lang es
```

## Gates / Scripts
- `python3 scripts/check_wc_contract.py --require-reason-key` — contract + describe + reason_key checks
- `python3 scripts/shadow_contract_check.py --require-reason-key` — cross-repo shadow runner
- `python3 scripts/verify_wc_ledger.py <ledger.jsonl|dir>` — verify replay hash-chain ledger
- `python3 scripts/build_wc_proof_bundle.py --no-snapshot` — deterministic manifest/snapshot proof bundle
- `python3 scripts/wc_mutation_smoke.py --seed 1337 --cases-per-action 8` — deterministic mutation smoke (no unhandled exceptions / bad shapes)
- `sh scripts/wc_repro_check.sh` — single-command reproducibility/gate smoke (contract, stdlib purity, wc_api tests, proof bundle)
- `python3 scripts/compose_dispute_letter.py --ledger <file.jsonl> --out-letter <letter.txt> --out-receipt <receipt.json> --claim-id ... --billed-cents ...` — fail-closed bilingual VoB dispute letter composer
- `python3 scripts/wc_pack_diff.py --old old.json --new new.json --key-field code --amount-field rate_cents` — deterministic fee/rate pack diff oracle
- `python3 scripts/direct_pay_audit.py --input bill.json [--output audit.json]` — one-call direct-pay audit (benchmark + coding sanity + preflight + next steps; informational)
- `sh scripts/wc_replay_check.sh` — replay + API smokes (optional `WC_LEDGER_DIR` appends ledger)
Default `--list-actions` output is backward-compatible (`ok`, `actions`, `action_count`). `--describe` adds `schema_version`, `lang`, and `descriptions`.

## Safety notes
- Stdlib-only, deterministic, no network.
- PII-sensitive actions require explicit salt; raw PII must not be exported.
- File outputs use atomic writes and symlink refusal.
- Preflight/gatekeeper return machine-readable block reasons; callers should fail closed.
- `wildcard_contract_snapshot` defaults to the built-in action list + fixture paths when args are omitted (`schema_version` 1.1; includes `action_count`/`default_fixture_paths`).
- CLI returns structured JSON errors on stdout (`ok:false`, `error.type/message`) and exit code `2`; payload must be a JSON object.

## Direct-Pay Dispute Ledger CLI
- See [DISPUTE_LEDGER_CLI.md](DISPUTE_LEDGER_CLI.md) for the hash-chained JSONL dispute ledger/packet CLI (`python3 -m keystone_dispute ...`).

## Real-World Examples
- See [Real-World Billing Dispute Examples](WILDCARDS_REAL_WORLD_EXAMPLES.md) for 5 practical billing-dispute workflows (informational only).
