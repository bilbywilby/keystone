package com.keystone.health.ui.audit

import java.math.BigDecimal
import java.time.Instant
import java.time.LocalDate

enum class AuditStatus { FLAGGED_OVERCHARGE, CLEAR, UNKNOWN }
enum class DataSourceKind { CHAQUOPY_AUDIT_V2, PLACEHOLDER }

data class ClaimLineItem(
    val lineId: String,
    val cptCode: String,
    val description: String,
    val units: Int,
    val billedCents: Long,
    val allowedCents: Long,
    val benchmarkCents: Long
)

data class ClaimAuditRecord(
    val claimId: String,
    val providerName: String,
    val carrierName: String,
    val ratingArea: String,
    val serviceDate: String,
    val appealDeadline: String,
    val status: AuditStatus,
    val totalBilledCents: Long,
    val totalAllowedCents: Long,
    val patientResponsibilityCents: Long,
    val statuteCitations: List<String> = emptyList(),
    val lineItems: List<ClaimLineItem> = emptyList()
)

data class AuditRunRequest(
    val claimId: String,
    val ratingArea: String,
    val serviceDate: LocalDate,
    val billedCents: Long,
    val allowedCents: Long,
    val responsibilityCents: Long
)

data class ProvenanceMeta(
    val sourceKind: DataSourceKind,
    val generatorId: String,
    val schemaVersion: String,
    val verifiedAtUtc: Instant
)

data class PaRateFiling(val id: String = "")

data class AuditSnapshot(
    val claims: List<ClaimAuditRecord>,
    val rateFilings: List<PaRateFiling>,
    val integritySummary: String,
    val provenance: ProvenanceMeta
)

sealed interface AuditRepositoryResult<out T> {
    data class Ok<T>(val value: T) : AuditRepositoryResult<T>
    data class Err(
        val code: String,
        val message: String,
        val cause: Throwable? = null
    ) : AuditRepositoryResult<Nothing>
}

interface KeystoneAuditRepository {
    suspend fun loadSnapshot(): AuditRepositoryResult<AuditSnapshot>
    suspend fun runAudit(request: AuditRunRequest): AuditRepositoryResult<ClaimAuditRecord>
    suspend fun queryRateFilings(
        ratingArea: String?,
        metalTier: String?,
        minApprovedPct: BigDecimal?
    ): AuditRepositoryResult<List<PaRateFiling>>

    suspend fun verifyBundleDigest(expectedSha256Hex: String): AuditRepositoryResult<Boolean>
}
