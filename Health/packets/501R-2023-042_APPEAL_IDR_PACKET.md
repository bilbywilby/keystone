# Appeal & IDR Evidence Packet

- **Packet ID:** PKT-501R-2023-042
- **Generated (UTC):** 2026-12-26T02:57:22Z
- **Engine / Rule-Pack Version:** 1.0 / 1.0
- **Filing Track:** 501R_FAP_DISPUTE <!-- INTERNAL_APPEAL | EXTERNAL_REVIEW | PA_DOI_COMPLAINT | NSA_FEDERAL_IDR | PA_ACT_252_IDR | 501R_FAP_DISPUTE -->
- **Jurisdiction / Rating Area:** PA / N/A
- **Claim Fingerprint (SHA-256):** ab9f75848d267ce1457e5b7bf4224b9a47b042c2ec7bd0f864f532e41531b826
- **Sanitized Patient / Subscriber Token (HMAC-SHA256):** 1cb48bd479c3f0c688a40055af9accc22ddc213cb30e666597a559f6a7152bd2
- **Payer / Plan ID:** POL-ECA-9912 (`ACA`)
- **Statutory Deadline / Filing Window:** 2025-05-10 (`-594` days remaining)
- **Packet Manifest Digest (SHA-256):** 2a8e3c2c626ccc7a3265a235c92891a2c8980c95110283bfeb9f7201eb39e4e2
---
## 1. Executive Summary & Relief Requested

- **Date(s) of Service:** 2021-05-10 to 2021-05-10
- **Place of Service / Network Status:** N/A / N/A
- **Total Billed:** 7200 cents (`$72.00`)
- **Plan Allowed / Paid:** 2800 cents / 2800 cents
- **Qualifying Payment Amount (QPA) / FMV Reference:** 6120 cents (`$61.20`) (MPFS in-network factor 0.85)
- **Patient Responsibility Asserted:** 2800 cents
- **Target Disputed Delta:** 0 cents
- **Requested Remedy:** Vacate time-barred balance; Cease 501(r) balance billing
---
## 2. Finding-to-Evidence Routing Matrix (`[HIGH]` & `[MEDIUM]`)

| Finding ID | Severity | Rule / Statute Code | Trigger Summary | Primary Exhibit IDs | Required Filing Action |
| :--- | :--- | :--- | :--- | :--- | :--- |
| F-01 | [HIGH] | PA_SOL_4YEAR | Claim is time-barred: date of service 2021-05-10 + 4YR = 2025-05-10, today is 2026-12-25 | EX-01, EX-02, EX-04 | Vacate time-barred balance |
| F-02 | [HIGH] | FIFTY_ONE_R_ECA | Balance billing during 501(r) ECA period: billed $72.00 vs allowed $28.00 (service date 2021-05-10 within ECA) | EX-01, EX-02, EX-04 | Cease 501(r) balance billing |
---
## 3. `[HIGH]` Severity Findings — Statutory & Hard-Cap Evidence

> Populate one subsection per `[HIGH]` finding emitted by `audit_engine.py`. Do not omit `denial_reason_integrity` status or statute citations.

### 3.1 PA_SOL_4YEAR — PA SOL time-barred

- **Statute / Regulation:** 42 Pa.C.S. § 5525
- **Denial Integrity Gate:** PASS
- **Payer / Collector Statement:** REDACTED (raw payer/collector text redacted for air-gapped filing)
- **Audit Computation:**
  - Observed Value: service_date 2021-05-10; SOL deadline 2025-05-10; today 2026-12-25
  - Statutory Ceiling / Threshold: 4 years
  - Variance: -594 days past deadline
- **Rebuttal Argument:**
  Vacate the time-barred balance: the claim's SOL window closed on 2025-05-10 and the balance can no longer be enforced as a current debt.
- **Attached Exhibits:** EX-01, EX-02, EX-04

### 3.1 FIFTY_ONE_R_ECA — 501(r) ECA balance-billing prohibition

- **Statute / Regulation:** 45 CFR 149
- **Denial Integrity Gate:** PASS
- **Payer / Collector Statement:** REDACTED (raw payer/collector text redacted for air-gapped filing)
- **Audit Computation:**
  - Observed Value: billed $72.00 vs allowed $28.00 (service date 2021-05-10 within ECA window 2010-03-23-present)
  - Statutory Ceiling / Threshold: No balance billing during ECA period
  - Variance: +$44.00 over allowed
- **Rebuttal Argument:**
  Cease all balance billing during the 501(r) moratorium window; the payer may only collect the allowed amount.
- **Attached Exhibits:** EX-01, EX-02, EX-04

---
## 5. Chronology & SOL / ECA Toll Ledger

| Date (`YYYY-MM-DD`) | Event Type | Actor | Reference / Notice ID | Impact on SOL / ECA Window | Source Exhibit |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 2021-05-10 | Date of Service | Provider (token-redacted) | 501R-2023-042 | Clock start / accrual anchor | EX-01 |
| N/A | EOB / Remittance Issued | N/A | N/A | Appeal / IDR window anchor | EX-02 |
| N/A | Billing / Collection / ECA Notice | N/A | N/A | N/A | EX-03 |
---
## 6. Exhibit Index & Integrity Manifest

| Exhibit ID | Artifact Filename | Role | MIME / Format | SHA-256 Digest | Redaction / Scrub Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `EX-01` | `501R-2023-042.json` | Explanation of Benefits | `application/json` | `d41284fedf6ca3dc93d28c651821326ec93c2147449ca90f37ed4cfddfbb5a5e` | HMAC-SHA256 scrubbed |
| `EX-02` | `501R-2023-042.json` | Itemized UB-04 / CMS-1500 | `application/json` | `d41284fedf6ca3dc93d28c651821326ec93c2147449ca90f37ed4cfddfbb5a5e` | HMAC-SHA256 scrubbed |
| `EX-03` | `501R-2023-042_qpa_mpfs.md` | QPA / MPFS / GPCI Calculation | `text/markdown` | `3e1140eec2b7ab3a2612f41bf6165fdbd88fd458b13e883567c163f88af0cb9b` | Verified deterministic |
| `EX-04` | `501R-2023-042.json` | Collection / ECA / FAP Notice | `application/json` | `d41284fedf6ca3dc93d28c651821326ec93c2147449ca90f37ed4cfddfbb5a5e` | HMAC-SHA256 scrubbed |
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
