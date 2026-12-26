# Appeal & IDR Evidence Packet

- **Packet ID:** PKT-NSA-2023-017
- **Generated (UTC):** 2026-12-26T02:57:22Z
- **Engine / Rule-Pack Version:** 1.0 / 1.0
- **Filing Track:** NSA_FEDERAL_IDR <!-- INTERNAL_APPEAL | EXTERNAL_REVIEW | PA_DOI_COMPLAINT | NSA_FEDERAL_IDR | PA_ACT_252_IDR | 501R_FAP_DISPUTE -->
- **Jurisdiction / Rating Area:** PA / N/A
- **Claim Fingerprint (SHA-256):** 64d15834934612f28e306c62542f78de9c251c2e0b7963c51d052aefd88eb275
- **Sanitized Patient / Subscriber Token (HMAC-SHA256):** 4d2496bf0e5f7c0bd489a58a2b61de24c6ee157d7e41a9356046acf999cd64c7
- **Payer / Plan ID:** POL-OON-4451 (`ACA`)
- **Statutory Deadline / Filing Window:** 2027-06-20 (`177` days remaining)
- **Packet Manifest Digest (SHA-256):** c52a0c404ae975e68216d4ab6bf56369bdb8efd11510890373ddc2d51045f117
---
## 1. Executive Summary & Relief Requested

- **Date(s) of Service:** 2023-06-20 to 2023-06-20
- **Place of Service / Network Status:** N/A / N/A
- **Total Billed:** 9800 cents (`$98.00`)
- **Plan Allowed / Paid:** 3500 cents / 2100 cents
- **Qualifying Payment Amount (QPA) / FMV Reference:** 8330 cents (`$83.30`) (MPFS in-network factor 0.85)
- **Patient Responsibility Asserted:** 2100 cents
- **Target Disputed Delta:** 1400 cents
- **Requested Remedy:** Cease 501(r) balance billing
---
## 2. Finding-to-Evidence Routing Matrix (`[HIGH]` & `[MEDIUM]`)

| Finding ID | Severity | Rule / Statute Code | Trigger Summary | Primary Exhibit IDs | Required Filing Action |
| :--- | :--- | :--- | :--- | :--- | :--- |
| F-01 | [HIGH] | FIFTY_ONE_R_ECA | Balance billing during 501(r) ECA period: billed $98.00 vs allowed $35.00 (service date 2023-06-20 within ECA) | EX-01, EX-02, EX-04 | Cease 501(r) balance billing |
---
## 3. `[HIGH]` Severity Findings — Statutory & Hard-Cap Evidence

> Populate one subsection per `[HIGH]` finding emitted by `audit_engine.py`. Do not omit `denial_reason_integrity` status or statute citations.

### 3.1 FIFTY_ONE_R_ECA — 501(r) ECA balance-billing prohibition

- **Statute / Regulation:** 45 CFR 149
- **Denial Integrity Gate:** PASS
- **Payer / Collector Statement:** REDACTED (raw payer/collector text redacted for air-gapped filing)
- **Audit Computation:**
  - Observed Value: billed $98.00 vs allowed $35.00 (service date 2023-06-20 within ECA window 2010-03-23-present)
  - Statutory Ceiling / Threshold: No balance billing during ECA period
  - Variance: +$63.00 over allowed
- **Rebuttal Argument:**
  Cease all balance billing during the 501(r) moratorium window; the payer may only collect the allowed amount.
- **Attached Exhibits:** EX-01, EX-02, EX-04

---
## 5. Chronology & SOL / ECA Toll Ledger

| Date (`YYYY-MM-DD`) | Event Type | Actor | Reference / Notice ID | Impact on SOL / ECA Window | Source Exhibit |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 2023-06-20 | Date of Service | Provider (token-redacted) | NSA-2023-017 | Clock start / accrual anchor | EX-01 |
| N/A | EOB / Remittance Issued | N/A | N/A | Appeal / IDR window anchor | EX-02 |
| N/A | Billing / Collection / ECA Notice | N/A | N/A | N/A | EX-03 |
---
## 6. Exhibit Index & Integrity Manifest

| Exhibit ID | Artifact Filename | Role | MIME / Format | SHA-256 Digest | Redaction / Scrub Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `EX-01` | `NSA-2023-017.json` | Explanation of Benefits | `application/json` | `4dbe4db2b176c87c931be622d6328d02038b3ec3d0dcd71c761412d5caa67c5e` | HMAC-SHA256 scrubbed |
| `EX-02` | `NSA-2023-017.json` | Itemized UB-04 / CMS-1500 | `application/json` | `4dbe4db2b176c87c931be622d6328d02038b3ec3d0dcd71c761412d5caa67c5e` | HMAC-SHA256 scrubbed |
| `EX-03` | `NSA-2023-017_qpa_mpfs.md` | QPA / MPFS / GPCI Calculation | `text/markdown` | `95b827fac1ca56acb43715073772632c26fc20237fc86d2972de2f98bfca1608` | Verified deterministic |
| `EX-04` | `NSA-2023-017.json` | Collection / ECA / FAP Notice | `application/json` | `4dbe4db2b176c87c931be622d6328d02038b3ec3d0dcd71c761412d5caa67c5e` | HMAC-SHA256 scrubbed |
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
