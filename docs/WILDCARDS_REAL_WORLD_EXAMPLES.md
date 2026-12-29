# Wildcards Real-World Examples (Informational)

These examples show how to use Keystone Health wildcards on common billing disputes. They are **informational only, not legal advice**. Verify dates, coverage, and plan terms with your EOB, itemized bill, and plan documents (EOC/SBC).

## 1) EOB math does not add up (claim vs. EOB)

**Situation:** The bill shows $1,000 billed, insurer allowed $800, paid $600, but the EOB says patient owes $100 (missing $100).

**Action:** `contradiction_detector` (or `reconciliation_graph`)

```bash
python3 -m wildcards.wc_api --action contradiction_detector --input - <<'JSON'
{"lines":[{"line_id":"1","billed_cents":100000,"allowed_cents":80000,"paid_cents":60000,"patient_cents":10000,"cpt":"99213","eob_cpt":"99213"}]}
JSON
```

**What to look for:** `CONSERVATION_MISMATCH` / `ok:false`. Next step: request an itemized EOB/bill correction and keep the evidence IDs.

## 2) Possible out-of-network/surprise bill

**Situation:** An out-of-network visit billed $5,000; QPA/allowed reference is $2,000 and state cap applies.

**Action:** `wc06_oon`

```bash
python3 -m wildcards.wc_api --action wc06_oon --input - <<'JSON'
{"billed_cents":500000,"qpa_cents":200000,"state_law_cap_cents":100000}
JSON
```

**What to look for:** estimated exposure/dispute amounts in cents. Next step: compare with EOB/EOC and use `case_next_steps` (informational checklist).

## 3) Unverified contract term — do not send a final demand yet

**Situation:** You have a verified adjustment, but a plan "carve-out" amount is not backed by written EOC/SBC.

**Action:** `dispute_letter_compose` (fail-closed)

```bash
python3 -m wildcards.wc_api --action dispute_letter_compose --input - <<'JSON'
{"claim_id":"CLM-100","billed_cents":50000,"lines":[
  "{\"term_id\":\"VOB-1\",\"claim_id\":\"CLM-100\",\"status\":\"VERIFIED\",\"amount_cents\":15000,\"citation\":\"45 CFR 149.110\",\"description\":\"Verified floor\"}",
  "{\"term_id\":\"VOB-2\",\"claim_id\":\"CLM-100\",\"status\":\"UNVERIFIED_CONTRACT_TERM\",\"amount_cents\":8000,\"citation\":\"\",\"description\":\"Unconfirmed carve-out\"}"
]}
JSON
```

**What to look for:** `blocked:true`, `final_demand_cents:null`, bilingual letter with "WITHHELD/RETENIDO", and `next_steps_en/es`. Next step: request written EOC/SBC verification for the unverified term.

## 4) Deadline/appeal window may be expired

**Situation:** Service/appeal anchor was 2025-01-01 and the window is 180 days; you're checking on 2026-12-29.

**Action:** `statute_window` or `dispute_letter_compose` with `statute_window`

```bash
python3 -m wildcards.wc_api --action statute_window --input - <<'JSON'
{"statute_id":"PA_APPEAL_180D","effective_from":"2020-01-01","effective_to":null,"sol_days":180,"date_of_service":"2025-01-01","anchor_date":"2025-01-01"}
JSON
```

**What to look for:** `deadline_date` and active status. For a composer warning, pass `statute_window` with `evaluation_date`; the letter/receipt will flag `EXPIRED_WINDOW` in EN/ES. Next step: verify exact dates and consult a qualified advocate.

## 5) Safe export before sharing with an advocate

**Situation:** You need to share a case summary but it may contain email/SSN/phone or a small cohort.

**Action:** `disclosure_preflight` (or `telemetry_export_gate` for public export)

```bash
python3 -m wildcards.wc_api --action disclosure_preflight --input - <<'JSON'
{"text":"Patient email test@example.com SSN 123-45-6789","cohort_size":3,"min_k":5}
JSON
```

**What to look for:** `ok:false` with `PII_DETECTED` / `K_ANONYMITY_BELOW_MIN`. Next step: redact PII (`wc05_scrub`/`pii_safe_export`) and only export aggregated data that meets the cohort threshold.
