# Wildcards Real-World Examples (Billing Disputes)

> Informational reference only; not legal or financial advice. Verify amounts, dates, and coverage terms against plan documents (EOC/SBC), EOBs, and applicable notices.

| # | Scenario | Primary action(s) | What it catches | Safe next step |
|---|---|---|---|---|
| 1 | EOB math mismatch | `contradiction_detector` / `reconciliation_graph` | Line amounts/codes/dates don't add up | Request corrected itemized EOB/bill; keep evidence IDs |
| 2 | Out-of-network / surprise bill | `wc06_oon` | Possible OON exposure/dispute amount | Compare with EOB/EOC and plan/network notices |
| 3 | Unverified contract term | `dispute_letter_compose` | Final demand would be based on unverified term | Withhold final demand; request written EOC/SBC verification |
| 4 | Expired/missed deadline | `statutory_window` / composer `statute_window` | Deadline window may be expired/inactive | Verify exact dates before filing; consult qualified advocate |
| 5 | PII-safe sharing/export | `disclosure_preflight` / `telemetry_export_gate` | PII or small-cohort disclosure risk | Redact/mask PII and meet cohort threshold before sharing |
| 6 | Direct-pay bill vs posted/state benchmark | `direct_pay_benchmark` | Billed lines above benchmark threshold (e.g. +10%) | Verify benchmark source/date; use flagged lines in dispute packet |
| 7 | Direct-pay vs OON/NSA compare | `direct_pay_vs_oon_diff` | Side-by-side cash benchmark vs OON/NSA exposure | Verify benchmark + EOB/plan terms before choosing path |
| 8 | One-call direct-pay audit pack | `direct_pay_audit_pack` | Benchmark + coding sanity + disclosure preflight + next steps | Fix missing source/disclosure; then compile dispute packet |
| 9 | Posted cash-rate snapshot diff | `cash_rate_snapshot_diff` | Billed lines above posted cash snapshot (+threshold) | Verify snapshot source/date/hash before disputing |
| 10 | Lowest defensible reference ceiling | `reference_ceiling` | Lowest verified reference (posted/median/Medicare) + ceiling | Use lowest verified ceiling with provenance |

## 1) EOB math does not add up (claim vs. EOB)
**Action:** `contradiction_detector` (or `reconciliation_graph`)
```bash
python3 -m wildcards.wc_api --action contradiction_detector --input - <<'JSON'
{"lines":[{"line_id":"1","billed_cents":100000,"allowed_cents":80000,"paid_cents":60000,"patient_cents":10000,"cpt":"99213","eob_cpt":"99213"}]}
JSON
```
**Look for:** `ok:false`, `CONSERVATION_MISMATCH` (or code/date mismatches). Amounts are integer cents.

## 2) Possible out-of-network/surprise bill
**Action:** `wc06_oon`
```bash
python3 -m wildcards.wc_api --action wc06_oon --input - <<'JSON'
{"billed_cents":500000,"qpa_cents":200000,"plan_paid_cents":150000,"sb1071_cap_cents":100000,"has_act252_disclosure":false}
JSON
```
**Look for:** estimated exposure/dispute amounts (cents). Confirm with EOB/EOC and applicable notices.

## 3) Unverified contract term — withhold final demand (fail-closed)
**Action:** `dispute_letter_compose`
```bash
python3 -m wildcards.wc_api --action dispute_letter_compose --input - <<'JSON'
{"claim_id":"CLM-100","billed_cents":50000,"lines":[
  "{\"term_id\":\"VOB-1\",\"claim_id\":\"CLM-100\",\"status\":\"VERIFIED\",\"amount_cents\":15000,\"citation\":\"45 CFR 149.110\",\"description\":\"Verified floor\"}",
  "{\"term_id\":\"VOB-2\",\"claim_id\":\"CLM-100\",\"status\":\"UNVERIFIED_CONTRACT_TERM\",\"amount_cents\":8000,\"citation\":\"\",\"description\":\"Unconfirmed carve-out\"}"
]}
JSON
```
**Look for:** `blocked:true`, `final_demand_cents:null`, bilingual WITHHELD/RETENIDO letter, and `next_steps_en/es`.

## 4) Deadline/appeal window warning
**Action:** `statutory_window` (or pass `statute_window` to `dispute_letter_compose`)
```bash
python3 -m wildcards.wc_api --action statute_window --input - <<'JSON'
{"statute_id":"PA_APPEAL_180D","effective_from":"2020-01-01","effective_to":null,"sol_days":180,"date_of_service":"2025-01-01","anchor_date":"2025-01-01"}
JSON
```
**Look for:** `deadline_date` / active status. Composer can flag `EXPIRED_WINDOW` in EN/ES when `evaluation_date` is past deadline.

## 5) PII-safe sharing/export
**Action:** `disclosure_preflight` (or `telemetry_export_gate` for public export)
```bash
python3 -m wildcards.wc_api --action disclosure_preflight --input - <<'JSON'
{"text":"Patient email test@example.com SSN 123-45-6789","cohort_size":3,"min_k":5}
JSON
```
**Look for:** `ok:false` with `PII_DETECTED` / `K_ANONYMITY_BELOW_MIN`. Redact/mask before sharing.

## 6) Direct-pay bill vs posted/state benchmark (no-insurer scenario)
**Action:** `direct_pay_benchmark`
```bash
python3 -m wildcards.wc_api --action direct_pay_benchmark --input - <<'JSON'
{"threshold_pct":10,"benchmark_source":"hospital_posted_price","benchmark_date":"2026-01-01","lines":[{"line_id":"1","code":"99213","billed_cents":15000,"benchmark_cents":10000},{"line_id":"2","code":"71046","billed_cents":10000,"benchmark_cents":10000}]}
JSON
```
**Look for:** `flagged_count`, per-line `over_threshold`/`delta_cents`, and `source_verified`. If source/date is missing, result is fail-closed (`ok:false`, `UNVERIFIED_BENCHMARK_SOURCE`). Informational only.

## 7) Direct-pay vs OON/NSA side-by-side (no-insurer / coverage comparison)
**Action:** `direct_pay_vs_oon_diff`
```bash
python3 -m wildcards.wc_api --action direct_pay_vs_oon_diff --input - <<'JSON'
{"claim_id":"CLM-DP-2","billed_cents":500000,"qpa_cents":200000,"plan_paid_cents":150000,"sb1071_cap_cents":100000,"has_act252_disclosure":false,"threshold_pct":10,"benchmark_source":"hospital_posted_price","benchmark_date":"2026-01-01","lines":[{"line_id":"1","code":"99213","billed_cents":500000,"benchmark_cents":300000}]}
JSON
```
**Look for:** side-by-side `direct_pay_benchmark` + `oon_exposure`, `offer_tiers_cents`, and verification issues (`UNVERIFIED_BENCHMARK_SOURCE`, `OON_TERMS_REQUIRE_VERIFICATION`). Informational only.

## 8) One-call direct-pay audit pack (no-insurer scenario)
**Action:** `direct_pay_audit_pack` (or `scripts/direct_pay_audit.py`)
```bash
python3 -m wildcards.wc_api --action direct_pay_audit_pack --input - <<'JSON'
{"claim_id":"CLM-DP-1","threshold_pct":10,"benchmark_source":"hospital_posted_price","benchmark_date":"2026-01-01","text":"no PII here","cohort_size":20,"min_k":11,"lang":"en","lines":[{"line_id":"1","code":"99213","date_of_service":"2026-01-01","units":1,"billed_cents":15000,"benchmark_cents":10000}]}
JSON
```
**Look for:** `ok/ready_to_compile`, benchmark over-threshold lines, coding sanity issues, disclosure/preflight status, and plain-language next steps. Informational only.

## 10) Lowest defensible reference ceiling (posted cash + median + Medicare)
**Action:** `reference_ceiling`
```bash
python3 -m wildcards.wc_api --action reference_ceiling --input - <<'JSON'
{"snapshot_source":"local_packs","snapshot_date":"2026-01-01","threshold_pct":10,"lines":[{"line_id":"1","code":"99213","billed_cents":15000}],"posted_cash_rates":[{"code":"99213","cents":9000}],"state_median_rates":[{"code":"99213","cents":10000}]}
JSON
```
**Look for:** `lowest_reference_source/cents`, `ceiling_cents`, `over_ceiling`, and provenance/hash. Informational only.

## 9) Posted cash-rate snapshot diff
**Action:** `cash_rate_snapshot_diff`
```bash
python3 -m wildcards.wc_api --action cash_rate_snapshot_diff --input - <<'JSON'
{"snapshot_source":"hospital_mrf","snapshot_date":"2026-01-01","threshold_pct":10,"lines":[{"line_id":"1","code":"99213","billed_cents":15000}],"posted_rates":[{"code":"99213","posted_cash_cents":10000}]}
JSON
```
**Look for:** `flagged_count`, `snapshot_sha256`, missing-rate issues, and source/date verification. Informational only.
