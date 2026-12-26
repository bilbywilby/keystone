# Appeal & IDR Evidence Packet

- **Packet ID:** `{{PACKET_ID}}`
- **Generated (UTC):** `{{GENERATED_UTC}}`
- **Engine / Rule-Pack Version:** `{{ENGINE_VERSION}}` / `{{RULE_PACK_VERSION}}`
- **Filing Track:** `{{FILING_TRACK}}` <!-- INTERNAL_APPEAL | EXTERNAL_REVIEW | PA_DOI_COMPLAINT | NSA_FEDERAL_IDR | PA_ACT_252_IDR | 501R_FAP_DISPUTE -->
- **Jurisdiction / Rating Area:** `{{JURISDICTION}}` / `{{RATING_AREA}}` <!-- e.g., PA / RA1-RA9 -->
- **Claim Fingerprint (SHA-256):** `{{CLAIM_FINGERPRINT_SHA256}}`
- **Sanitized Patient / Subscriber Token (HMAC-SHA256):** `{{PATIENT_TOKEN_HMAC}}`
- **Payer / Plan ID:** `{{PAYER_ID}}` (`{{PLAN_TYPE}}`) <!-- ACA | ERISA | COMMERCIAL | MEDICAID_MC -->
- **Statutory Deadline / Filing Window:** `{{DEADLINE_DATE}}` (`{{DAYS_REMAINING}}` days remaining)
- **Packet Manifest Digest (SHA-256):** `{{PACKET_MANIFEST_SHA256}}`

---

## 1. Executive Summary & Relief Requested

- **Date(s) of Service:** `{{DOS_START}}` to `{{DOS_END}}`
- **Place of Service / Network Status:** `{{POS_CODE}}` / `{{NETWORK_STATUS}}` <!-- INN | OON | OUT_OF_AREA -->
- **Total Billed:** `{{BILLED_CENTS}}` cents (`${{BILLED_USD}}`)
- **Plan Allowed / Paid:** `{{ALLOWED_CENTS}}` cents / `{{PAID_CENTS}}` cents
- **Qualifying Payment Amount (QPA) / FMV Reference:** `{{QPA_OR_FMV_CENTS}}` cents (`{{BENCHMARK_SOURCE}}`)
- **Patient Responsibility Asserted:** `{{PATIENT_RESP_CENTS}}` cents
- **Target Disputed Delta:** `{{DISPUTED_DELTA_CENTS}}` cents
- **Requested Remedy:** `{{REQUESTED_REMEDY}}` <!-- e.g., Recalculate cost-sharing to INN QPA, cease ECA, vacate time-barred balance, IDR award -->

---

## 2. Finding-to-Evidence Routing Matrix (`[HIGH]` & `[MEDIUM]`)

| Finding ID | Severity | Rule / Statute Code | Trigger Summary | Primary Exhibit IDs | Required Filing Action |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `{{FINDING_ID_1}}` | `[HIGH]` | `{{RULE_CODE_1}}` | `{{SUMMARY_1}}` | `EX-01`, `EX-02` | `{{ACTION_1}}` |
| `{{FINDING_ID_2}}` | `[HIGH]` | `{{RULE_CODE_2}}` | `{{SUMMARY_2}}` | `EX-03` | `{{ACTION_2}}` |
| `{{FINDING_ID_3}}` | `[MEDIUM]` | `{{RULE_CODE_3}}` | `{{SUMMARY_3}}` | `EX-04`, `EX-05` | `{{ACTION_3}}` |

---

## 3. `[HIGH]` Severity Findings — Statutory & Hard-Cap Evidence

> Populate one subsection per `[HIGH]` finding emitted by `audit_engine.py`. Do not omit `denial_reason_integrity` status or statute citations.

### 3.1 `{{HIGH_FINDING_ID}}` — `{{HIGH_RULE_TITLE}}`

- **Statute / Regulation:** `{{STATUTE_CITATION}}` <!-- e.g., 45 CFR 149; PA SB 1071; PA Act 252-2023; 26 CFR 1.501(r)-6; 42 Pa.C.S. § 5525; FDCPA/FCEUA -->
- **Denial Integrity Gate:** `{{DENIAL_INTEGRITY_STATUS}}` <!-- PASS | FAIL_BLACKLIST | FAIL_PA_ZERO_PAYMENT | MISSING_RATIONALE -->
- **Payer / Collector Statement:** `{{PAYER_DENIAL_TEXT_REDACTED}}`
- **Audit Computation:**
  - Observed Value: `{{OBSERVED_VALUE}}`
  - Statutory Ceiling / Threshold: `{{THRESHOLD_VALUE}}`
  - Variance: `{{VARIANCE_VALUE}}`
- **Rebuttal Argument:**
  `{{HIGH_REBUTTAL_NARRATIVE}}`
- **Attached Exhibits:** `{{HIGH_EXHIBIT_LIST}}`

---

## 4. `[MEDIUM]` Severity Findings — Valuation, Coding & Integrity Evidence

> Populate one subsection per `[MEDIUM]` finding (e.g., MPFS/GPCI variance, multi-method outlier consensus, modifier/bundling mismatch, incomplete denial rationale).

### 4.1 `{{MEDIUM_FINDING_ID}}` — `{{MEDIUM_RULE_TITLE}}`

- **Benchmark / Method:** `{{BENCHMARK_OR_METHOD}}` <!-- MPFS+GPCI | MAD_IQR_PCT_CONSENSUS | NCCI_PTP -->
- **Consensus Telemetry:** MAD=`{{MAD_FLAG}}`, IQR=`{{IQR_FLAG}}`, Percentile=`{{PCT_FLAG}}` (Agreement: `{{AGREEMENT_COUNT}}`/3)
- **Line-Item Delta Table:**

| Line # | CPT/HCPCS | Modifiers | Units | Billed (¢) | Benchmark (¢) | Delta (¢) | Exhibit Ref |
| :--- | :--- | :--- | :--- | ---: | ---: | ---: | :--- |
| `{{L1}}` | `{{CPT1}}` | `{{MOD1}}` | `{{U1}}` | `{{B1}}` | `{{REF1}}` | `{{D1}}` | `EX-02` |

- **Rebuttal / Coding Position:**
  `{{MEDIUM_REBUTTAL_NARRATIVE}}`

---

## 5. Chronology & SOL / ECA Toll Ledger

| Date (`YYYY-MM-DD`) | Event Type | Actor | Reference / Notice ID | Impact on SOL / ECA Window | Source Exhibit |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `{{DOS_START}}` | Date of Service | `{{PROVIDER_TOKEN}}` | `{{CLAIM_REF}}` | Clock start / accrual anchor | `EX-01` |
| `{{EOB_DATE}}` | EOB / Remittance Issued | `{{PAYER_ID}}` | `{{EOB_REF}}` | Appeal / IDR window anchor | `EX-02` |
| `{{NOTICE_DATE}}` | Billing / Collection / ECA Notice | `{{COLLECTOR_TOKEN}}` | `{{NOTICE_REF}}` | `{{SOL_OR_501R_STATUS}}` | `EX-03` |

---

## 6. Exhibit Index & Integrity Manifest

| Exhibit ID | Artifact Filename | Role | MIME / Format | SHA-256 Digest | Redaction / Scrub Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `EX-01` | `{{FILE_EOB}}` | Explanation of Benefits | `application/pdf` | `{{SHA_EX01}}` | HMAC-SHA256 scrubbed |
| `EX-02` | `{{FILE_ITEMIZED}}` | Itemized UB-04 / CMS-1500 | `application/json` | `{{SHA_EX02}}` | HMAC-SHA256 scrubbed |
| `EX-03` | `{{FILE_QPA_CALC}}` | QPA / MPFS / GPCI Calculation | `text/markdown` | `{{SHA_EX03}}` | Verified deterministic |
| `EX-04` | `{{FILE_NOTICE}}` | Collection / ECA / FAP Notice | `application/pdf` | `{{SHA_EX04}}` | HMAC-SHA256 scrubbed |

---

## 7. Attestation, Submission Receipt & Next Actions

- **Prepared By (Role / Handle):** `{{PREPARER_ID}}`
- **Submission Channel & Portal ID:** `{{CHANNEL}}` / `{{TRACKING_ID}}`
- **Hold / Escalation Triggers:**
  - If no acknowledgment within `{{ACK_SLA_DAYS}}` days: escalate to `{{REGULATOR_CONTACT}}`.
  - If active ECA continues during pending FAP/IDR: log `501R_ECA_BREACH` and attach timestamped notice proof.

Mapping Notes for cli_driver.py Integration
 * Severity gating: Require at least one section under 3.x or 4.x before emitting a filing-ready packet; block automated IDR export if denial_reason_integrity is MISSING_RATIONALE without an explicit analyst override flag.
 * Key-rotation safety: Record the salt/key-version label in {{PATIENT_TOKEN_HMAC}} metadata (never the raw secret) so multi-year appeals remain joinable across HMAC key rotations.
 * Bundle verification: Generate {{PACKET_MANIFEST_SHA256}} over the sorted Exhibit Index digests plus the rendered Markdown packet bytes prior to archival.
