# Appeal & IDR Evidence Packet

- **Packet ID:** PKT-EXP-2023-001
- **Generated (UTC):** 2026-12-26T02:57:22Z
- **Engine / Rule-Pack Version:** 1.0 / 1.0
- **Filing Track:** PA_DOI_COMPLAINT <!-- INTERNAL_APPEAL | EXTERNAL_REVIEW | PA_DOI_COMPLAINT | NSA_FEDERAL_IDR | PA_ACT_252_IDR | 501R_FAP_DISPUTE -->
- **Jurisdiction / Rating Area:** PA / N/A
- **Claim Fingerprint (SHA-256):** ff58ee8050e518efd5ad27dc5a144c00b1e76dc4f70206148b03dc2431c2e652
- **Sanitized Patient / Subscriber Token (HMAC-SHA256):** 1d2611194564991724160afbc1dfb7544ad22fc48e02545d1a1fc44e5f0ba55e
- **Payer / Plan ID:** POL-HEALTH-8823 (`ACA`)
- **Statutory Deadline / Filing Window:** 2024-01-15 (`-1075` days remaining)
- **Packet Manifest Digest (SHA-256):** ed947d4b645857624734488bb32f862c697621e269454b1daed7594bd26cd627
---
## 1. Executive Summary & Relief Requested

- **Date(s) of Service:** 2020-01-15 to 2020-01-15
- **Place of Service / Network Status:** N/A / N/A
- **Total Billed:** 12500 cents (`$125.00`)
- **Plan Allowed / Paid:** 8500 cents / 0 cents
- **Qualifying Payment Amount (QPA) / FMV Reference:** 10625 cents (`$106.25`) (MPFS in-network factor 0.85)
- **Patient Responsibility Asserted:** 0 cents
- **Target Disputed Delta:** 8500 cents
- **Requested Remedy:** Vacate time-barred balance; Cease 501(r) balance billing; Provide formal denial rationale
---
## 2. Finding-to-Evidence Routing Matrix (`[HIGH]` & `[MEDIUM]`)

| Finding ID | Severity | Rule / Statute Code | Trigger Summary | Primary Exhibit IDs | Required Filing Action |
| :--- | :--- | :--- | :--- | :--- | :--- |
| F-01 | [HIGH] | PA_SOL_4YEAR | Claim is time-barred: date of service 2020-01-15 + 4YR = 2024-01-15, today is 2026-12-25 | EX-01, EX-02, EX-04 | Vacate time-barred balance |
| F-02 | [HIGH] | FIFTY_ONE_R_ECA | Balance billing during 501(r) ECA period: billed $125.00 vs allowed $85.00 (service date 2020-01-15 within ECA) | EX-01, EX-02, EX-04 | Cease 501(r) balance billing |
| F-03 | [MEDIUM] | FDCPA_FCEUA_VAGUE_DENIAL | Vague denial reason detected: 'other' — may not satisfy FDCPA/FCEUA rationale requirements | EX-01 | Provide formal denial rationale |
---
## 3. `[HIGH]` Severity Findings — Statutory & Hard-Cap Evidence

> Populate one subsection per `[HIGH]` finding emitted by `audit_engine.py`. Do not omit `denial_reason_integrity` status or statute citations.

### 3.1 PA_SOL_4YEAR — PA SOL time-barred

- **Statute / Regulation:** 42 Pa.C.S. § 5525
- **Denial Integrity Gate:** FAIL_BLACKLIST
- **Payer / Collector Statement:** REDACTED (raw payer/collector text redacted for air-gapped filing)
- **Audit Computation:**
  - Observed Value: service_date 2020-01-15; SOL deadline 2024-01-15; today 2026-12-25
  - Statutory Ceiling / Threshold: 4 years
  - Variance: -1075 days past deadline
- **Rebuttal Argument:**
  Vacate the time-barred balance: the claim's SOL window closed on 2024-01-15 and the balance can no longer be enforced as a current debt.
- **Attached Exhibits:** EX-01, EX-02, EX-04

### 3.1 FIFTY_ONE_R_ECA — 501(r) ECA balance-billing prohibition

- **Statute / Regulation:** 45 CFR 149
- **Denial Integrity Gate:** FAIL_BLACKLIST
- **Payer / Collector Statement:** REDACTED (raw payer/collector text redacted for air-gapped filing)
- **Audit Computation:**
  - Observed Value: billed $125.00 vs allowed $85.00 (service date 2020-01-15 within ECA window 2010-03-23-present)
  - Statutory Ceiling / Threshold: No balance billing during ECA period
  - Variance: +$40.00 over allowed
- **Rebuttal Argument:**
  Cease all balance billing during the 501(r) moratorium window; the payer may only collect the allowed amount.
- **Attached Exhibits:** EX-01, EX-02, EX-04

---
## 4. `[MEDIUM]` Severity Findings — Valuation, Coding & Integrity Evidence

> Populate one subsection per `[MEDIUM]` finding (e.g., MPFS/GPCI variance, multi-method outlier consensus, modifier/bundling mismatch, incomplete denial rationale).

### 4.1 FDCPA_FCEUA_VAGUE_DENIAL — Vague denial rationale

- **Benchmark / Method:** FDCPA / FCEUA rationale requirements
- **Consensus Telemetry:** MAD=NA, IQR=NA, Percentile=NA (Agreement: 0/3)
- **Line-Item Delta Table:**

| Line # | CPT/HCPCS | Modifiers | Units | Billed (¢) | Benchmark (¢) | Delta (¢) | Exhibit Ref |
| :--- | :--- | :--- | :--- | ---: | ---: | ---: | :--- |
| 1 | N/A | N/A | N/A | N/A | N/A | N/A | N/A |

- **Rebuttal / Coding Position:**
  The vague rationale may not satisfy FDCPA/FCEUA rationale requirements.

---
## 5. Chronology & SOL / ECA Toll Ledger

| Date (`YYYY-MM-DD`) | Event Type | Actor | Reference / Notice ID | Impact on SOL / ECA Window | Source Exhibit |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 2020-01-15 | Date of Service | Provider (token-redacted) | EXP-2023-001 | Clock start / accrual anchor | EX-01 |
| N/A | EOB / Remittance Issued | N/A | N/A | Appeal / IDR window anchor | EX-02 |
| N/A | Billing / Collection / ECA Notice | N/A | N/A | N/A | EX-03 |
---
## 6. Exhibit Index & Integrity Manifest

| Exhibit ID | Artifact Filename | Role | MIME / Format | SHA-256 Digest | Redaction / Scrub Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `EX-01` | `EXP-2023-001.json` | Explanation of Benefits | `application/json` | `898ac382966384ad40c371054ad1c826ca86a6e886cb5fcf45b63f055b97c189` | HMAC-SHA256 scrubbed |
| `EX-02` | `EXP-2023-001.json` | Itemized UB-04 / CMS-1500 | `application/json` | `898ac382966384ad40c371054ad1c826ca86a6e886cb5fcf45b63f055b97c189` | HMAC-SHA256 scrubbed |
| `EX-03` | `EXP-2023-001_qpa_mpfs.md` | QPA / MPFS / GPCI Calculation | `text/markdown` | `22aed71911cb33618a9155656e041d190f4df042d47d5b0b2d5bced6e2d3eaad` | Verified deterministic |
| `EX-04` | `EXP-2023-001.json` | Collection / ECA / FAP Notice | `application/json` | `898ac382966384ad40c371054ad1c826ca86a6e886cb5fcf45b63f055b97c189` | HMAC-SHA256 scrubbed |
---
## 7. Attestation, Submission Receipt & Next Actions

- **Prepared By (Role / Handle):** Keystone Health Forensic Audit Engine (opencode)
- **Submission Channel & Portal ID:** N/A / N/A
- **Hold / Escalation Triggers:**
  - If no acknowledgment within 30 days: escalate to N/A.
  - If active ECA continues during pending FAP/IDR: log `501R_ECA_BREACH` and attach timestamped notice proof.

Mapping Notes for cli_driver.py Integration
 * Severity gating: Require at least one section under 3.x or 4.x before emitting a filing-ready packet; block automated IDR export if denial_reason_integrity is MISSING_RATIONALE without an explicit analyst override flag.
 * Key-rotation safety: Record the salt/key-version label in the sanitized patient token metadata (never the raw secret) so multi-year appeals remain joinable across HMAC key rotations.
 * Bundle verification: Generate the packet manifest digest over the sorted Exhibit Index digests plus the rendered Markdown packet bytes prior to archival.
