<!--
keystone_health_audit_engine_apa.md
APA-style technical specification for the Keystone Health forensic audit engine.
Normalized filename (was: KEPSTONE_HEALTH_AUDIT_ENGINE_APA.md).
Covers: schema.py, audit_engine.py, HMAC-SHA256 PII sanitization, COB Loop 2430,
integer-cent contracts, packet manifest/digest verification. Version 1.1.0.
-->
# Keystone Health Forensic Audit Engine: Technical Specification

**Author:** Keystone Health Engineering & Audit Documentation  
**Date:** December 26, 2026  
**Version:** 1.1.0 (schema/engine contract)  
**Author Note:** This document describes the Keystone Health forensic audit engine (`Health/src/schema.py`, `Health/src/audit_engine.py`, and related modules) in APA 7 style. It documents the implementation contracts present in this workspace. Test status was verified in this environment on 2026-12-26 (`python -m pytest -q Health/tests`: 62 passed, 63 subtests passed). Repository-specific runtime counts from earlier sessions are not claimed as re-executed unless stated.

## Abstract

The Keystone Health forensic audit engine provides deterministic, zero-external-dependency evaluation of medical claims, explanation-of-benefits (EOB) records, and collection/adjudication events under federal and Pennsylvania rules. Core integrity controls include (a) schema normalization and keyed HMAC-SHA256 sanitization across 16 personally identifiable information (PII) fields (`Health/src/schema.py`), (b) multi-rule compliance and denial-rationale gating (`Health/src/audit_engine.py`), and (c) SHA-256 exhibit/packet manifest verification (`Health/src/appeal_idr_packet.py`, `Health/src/appeal_packet_io.py`). Monetary values are represented as integer minor units (`*_cents`) to avoid floating-point rounding drift. The design follows secure-hash and keyed-hash standards from the National Institute of Standards and Technology (NIST; [FIPS PUB 180-4](https://csrc.nist.gov/pubs/fips/180-4/upd1/final)) and the Internet Engineering Task Force (IETF; [RFC 2104](https://www.rfc-editor.org/rfc/rfc2104)), and applies compliance checks relevant to the No Surprises Act implementing regulations ([45 C.F.R. Part 149](https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-B/part-149)).

## 1. Module Architecture and Specifications

### 1.1 Schema Normalization and Sanitization (`schema.py`)

`schema.py` defines canonical claim, line-item, and denial-rationale structures before rule evaluation.

- **Monetary representation.** Integer minor units (`*_cents`) enforce exact additive conservation across billed, allowed, paid, benchmark/Qualifying Payment Amount (QPA), and patient-responsibility fields. Validators reject `bool` and non-integer float values for cent fields.
- **PII sanitization boundary.** Sixteen designated PII fields (for example subscriber identifiers, medical record numbers, names, contact attributes, and account numbers) are transformed via keyed HMAC-SHA256 rather than raw storage or unsalted hashing. The key is supplied by environment/secret configuration; raw key material is not stored in outputs.
- **Denial rationale gate.** `validate_denial_reason_integrity()` classifies adjudication rationales against structural gates (e.g., `PASS`, `FAIL_BLACKLIST`, `FAIL_PA_ZERO_PAYMENT`, `MISSING_RATIONALE`) so unsubstantiated or zero-payment denials are surfaced before downstream appeal or Independent Dispute Resolution (IDR) export.
- **Deterministic identifiers.** Canonical record IDs/fingerprints and exhibit digests are validated as lowercase SHA-256 hex where required.

### 1.2 Forensic Audit Engine (`audit_engine.py`)

`audit_engine.py` evaluates normalized records and emits severity-tagged findings (`[HIGH]`, `[MEDIUM]`, `[LOW]`, `[INFO]`). Rule domains include:

- **Pennsylvania statute of limitations (SOL).** Evaluates accrual-to-action elapsed windows and tolling adjustments.
- **Fair debt collection practices.** Flags time-barred or prohibited collection/FCEUA exposure indicators.
- **No Surprises Act and Pennsylvania protections.** Checks out-of-network balance-billing and QPA/cost-sharing variance boundaries under [45 C.F.R. Part 149](https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-B/part-149).
- **Section 501(r) ECA controls.** Detects premature extraordinary collection actions relative to financial-assistance windows (26 U.S.C. § 501(r) implementing rules; see [26 CFR 1.501(r)-6](https://www.ecfr.gov/current/title-26/chapter-I/subchapter-A/part-1/subject-group-ECFR7bfd24e05cb84bb/section-1.501(r)-6)).
- **Valuation benchmarks.** Compares billed/allowed lines against Medicare Physician Fee Schedule (MPFS), locality adjustments, and consensus outlier signals.
- **Denial integrity.** Propagates `MISSING_RATIONALE` and zero-payment masking conditions.
- **Identifier and record format.** Validates canonical ID syntax and deduplication fingerprints.

### 1.3 Appeal/IDR Packet Rendering and I/O (`appeal_idr_packet.py`, `appeal_packet_io.py`)

The packet layer renders deterministic Markdown evidence packets and writes bytes atomically. It resolves exhibit digests from caller-provided digests or computes SHA-256 from exhibit bytes, normalizes manifest rows, and computes a packet digest over canonical packet content. Atomic write behavior (temp file + fsync + replace) prevents partial outputs.

## 2. Calculations and Derivations

This section provides the full derivations for the engine's core arithmetic and cryptographic controls.

### 2.1 Keyed HMAC-SHA256 Sanitization (Derivation)

**Purpose.** Produce deterministic, key-dependent pseudonyms for PII fields so records can be joined within an authorized key epoch without storing raw PII.

**Definitions.** Let `H` be SHA-256 ([NIST FIPS PUB 180-4](https://csrc.nist.gov/pubs/fips/180-4/upd1/final)). Let block size `B = 64` bytes (SHA-256 input block). Let `ipad = 0x36` repeated `B` times and `opad = 0x5c` repeated `B` times. Let `K_e` be the secret key for epoch `e`, and let `m_i` be the canonical UTF-8 encoding of PII field `i` (`i = 1..16`) with delimiter framing.

**Key normalization.**

```text
K'_e = H(K_e) || 0x00^(B-32)         if |K_e| > B
K'_e = K_e    || 0x00^(B-|K_e|)      if |K_e| < B
K'_e = K_e                            if |K_e| = B
```

**HMAC construction (RFC 2104).**

```text
HMAC(K_e, m_i) = H( (K'_e XOR opad) || H( (K'_e XOR ipad) || m_i ) )
```

**Substitution example (structure only; not a real key).** Suppose `m_1 = "member_id=ABC123"`, epoch `e=2026-01`, and `K_e` is a 32-byte secret. Then `|K_e| = 32 < 64`, so:

```text
K'_e = K_e || 0x00^(32)
inner = H( (K'_e XOR ipad) || "member_id=ABC123" )
tag_1 = H( (K'_e XOR opad) || inner )
```

The stored value is `tag_1` (hex), not `ABC123`.

**Verification / security property.** Given `tag_1` and `m_1` candidates, an attacker without `K_e` cannot feasibly compute matching tags or invert the mapping by rainbow table; precomputation must be keyed by `K_e` (Krawczyk et al., [RFC 2104](https://www.rfc-editor.org/rfc/rfc2104)). Rotating `K_e` to `K_{e+1}` produces unlinkable pseudonyms:

```text
HMAC(K_e, m_i) != HMAC(K_{e+1}, m_i) (with overwhelming probability)
```

### 2.2 Statute of Limitations (SOL) Elapsed-Window Arithmetic (Derivation)

**Purpose.** Determine whether a claim/collection action is within a statutory limitations window.

**Definitions.** Let `d0` be accrual date, `dt` be reference/action date, `Y` be statutory term in years, and `tau` be net tolling days (`tau` in integers; positive extends). Define `add_years(d0, Y)` as calendar-year addition preserving month/day where valid (with standard end-of-month handling).

**Formula.**

```text
deadline = add_years(d0, Y) + tau_days
is_expired = (dt > deadline)
days_past_deadline = (dt - deadline).days    when is_expired else 0
```

**Substitution (worked example).**

```text
d0 = 2020-01-15
Y  = 4 years
tau = 0 days
dt = 2026-06-01

deadline = add_years(2020-01-15, 4) + 0 days = 2024-01-15
is_expired = (2026-06-01 > 2024-01-15) = true
days_past_deadline = 2026-06-01 - 2024-01-15 = 868 days
```

**Interpretation.** The action date is 868 days after the 4-year deadline, so the SOL window is expired (subject to jurisdiction-specific tolling rules supplied as `tau`).

### 2.3 Integer-Cent Disputed Delta and Consensus Gate (Derivation)

**Purpose.** Compute dispute deltas exactly and require multi-method agreement before flagging a cost anomaly.

**Definitions.** All amounts are integer cents: billed `b`, allowed `a`, paid `p`, benchmark/QPA `q`, patient responsibility `r`. Detector indicators `I_MAD`, `I_IQR`, `I_P95` are in `{0,1}`.

**Formulas.**

```text
disputed_delta_cents = max(0, b - q)
patient_delta_cents  = max(0, r - r_allowed)
conservation_check   = (a + patient_share == b_adjusted)  (rule-specific)
consensus_score      = I_MAD + I_IQR + I_P95
is_anomaly           = (consensus_score >= 2)
```

**Substitution (worked example).**

```text
b = 125000 cents ($1,250.00)
q =  83000 cents ($830.00)
r =  42000 cents ($420.00)
r_allowed = 18000 cents ($180.00)

disputed_delta_cents = max(0, 125000 - 83000) = 42000 cents ($420.00)
patient_delta_cents  = max(0,  42000 - 18000) = 24000 cents ($240.00)

I_MAD = 1, I_IQR = 1, I_P95 = 0
consensus_score = 1 + 1 + 0 = 2
is_anomaly = (2 >= 2) = true
```

**Verification.** Using integer cents avoids binary floating-point artifacts (for example `0.1 + 0.2` representation error). The consensus gate reduces single-detector sensitivity to outlier flooding.

### 2.4 Packet Manifest Digest (Derivation)

**Purpose.** Bind rendered appeal/IDR packet content to the exact exhibit bytes.

**Definitions.** Exhibits are sorted pairs `(e_k, h_k)` for `k=1..n`, where `h_k = SHA256(bytes(e_k))` in lowercase hex. Let `M` be rendered packet Markdown containing a manifest placeholder. Let `M~` be `M` with the manifest placeholder removed/replaced by canonical manifest content as specified by the renderer.

**Formulas.**

```text
h_k = SHA256(exhibit_bytes_k)
manifest = CANONICAL_JSON([(e_1,h_1), ..., (e_n,h_n)])
H_pkt = SHA256( UTF8(M~_without_self_digest_field || manifest_binding) )
```

(Implementation binds manifest rows and packet body according to `appeal_idr_packet`'s canonical serialization.)

**Substitution (worked example).**

```text
e1 bytes = b"eob.pdf" contents -> h1 = sha256(...) = 3b7...c9
e2 bytes = b"bill.pdf" contents -> h2 = sha256(...) = a10...4f
manifest = [{"exhibit":"eob.pdf","sha256":"3b7...c9"},
            {"exhibit":"bill.pdf","sha256":"a10...4f"}]

If any byte in bill.pdf changes, h2 changes -> manifest changes -> H_pkt changes.
```

**Verification.** Any mutation to an exhibit payload or canonical packet body changes an input to SHA-256, so the packet digest changes with collision resistance bounded by SHA-256 properties ([NIST FIPS PUB 180-4](https://csrc.nist.gov/pubs/fips/180-4/upd1/final)).

## 3. Control Checklist (Audit Safety)

| Risk area | Threat / dark pattern | Defensive safeguard |
|---|---|---|
| Data ingestion | Duplicate submissions / replay | SHA-256 hashing and idempotent constraints |
| Financial integrity | Overpayment or negative values | Integer-cent validation and invariant checks |
| Statistical outliers | Extremes warping mean/stddev | Multi-method consensus (MAD + IQR + percentile) |
| Denial auditing | Vague placeholders / ambiguous $0 payments | Blacklist + explicit zero-payment rules |
| Parsing safety | ReDoS/backtracking regex | Linear-time patterns / constrained parsing |
| Temporal integrity | Rule-version drift | Date-bounded rules + recorded rule/version metadata |

## 4. Reproducibility Notes

Commands verified in this workspace on 2026-12-26:

```bash
python -m pytest -q Health/tests
# 62 passed, 63 subtests passed
```

## References

American Psychological Association. (2020). *Publication manual of the American Psychological Association* (7th ed.). https://doi.org/10.1037/0000165-000

Centers for Medicare & Medicaid Services. (n.d.). *No Surprises Act overview and rules*. U.S. Department of Health & Human Services. https://www.cms.gov/nosurprises

Internal Revenue Service. (n.d.). *Requirements for 501(c)(3) hospitals under the Affordable Care Act – Section 501(r)*. U.S. Department of the Treasury. https://www.irs.gov/charities-non-profits/charitable-organizations/requirements-for-501c3-hospitals-under-the-affordable-care-act-section-501r

Krawczyk, H., Bellare, M., & Canetti, R. (1997). *HMAC: Keyed-hashing for message authentication* (RFC 2104). Internet Engineering Task Force. https://www.rfc-editor.org/rfc/rfc2104

National Institute of Standards and Technology. (2015). *Secure Hash Standard (SHS)* (FIPS PUB 180-4). U.S. Department of Commerce. https://csrc.nist.gov/pubs/fips/180-4/upd1/final

No Surprises Act; Requirements Related to Surprise Billing, 45 C.F.R. Part 149 (2021). https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-B/part-149

Requirements for Community Health Needs Assessments and Financial Assistance Policies, 26 C.F.R. § 1.501(r)-6. https://www.ecfr.gov/current/title-26/chapter-I/subchapter-A/part-1/subject-group-ECFR7bfd24e05cb84bb/section-1.501(r)-6
