package com.keystone.health.ui.audit

// Clearly labelled demonstration records. No real member data. The user must
// explicitly load these from the empty claim ledger; they are never shown as
// though they were the patient's own claims.

val sampleAuditClaims: List<ClaimAuditRecord> = listOf(
    ClaimAuditRecord(
        claimId = "SAMPLE-001",
        providerName = "Sample Medical Group",
        carrierName = "Sample Health Plan",
        ratingArea = "RA3",
        serviceDate = "Jan 4, 2026 (sample)",
        appealDeadline = "Feb 3, 2026 (sample)",
        status = AuditStatus.FLAGGED_OVERCHARGE,
        totalBilledCents = 90000,
        totalAllowedCents = 52000,
        patientResponsibilityCents = 38000,
        statuteCitations = listOf("PA Sample Statute § 1"),
        lineItems = listOf(
            ClaimLineItem(
                lineId = "SAMPLE-001-L1",
                cptCode = "99213",
                description = "Sample office visit",
                units = 1,
                billedCents = 90000,
                allowedCents = 52000,
                benchmarkCents = 52000,
                flagNote = "Sample variance for demonstration only",
            )
        ),
    ),
    ClaimAuditRecord(
        claimId = "SAMPLE-002",
        providerName = "Sample Imaging Center",
        carrierName = "Sample Health Plan",
        ratingArea = "RA5",
        serviceDate = "Jan 20, 2026 (sample)",
        appealDeadline = "Not entered — add from your denial letter",
        status = AuditStatus.NEEDS_EOB,
        totalBilledCents = 120000,
        totalAllowedCents = 0,
        patientResponsibilityCents = 0,
        statuteCitations = emptyList(),
        lineItems = listOf(
            ClaimLineItem(
                lineId = "SAMPLE-002-L1",
                cptCode = "72100",
                description = "Sample imaging service",
                units = 1,
                billedCents = 120000,
                allowedCents = 0,
                benchmarkCents = 0,
            )
        ),
    ),
)
