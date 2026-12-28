package com.keystone.health.claimaudit

/**
 * Deterministic UiState mappers from audit engine outputs (DTOs) to the
 * Compose-facing snapshot models. These are pure functions: no view-model
 * or coroutine state is involved, so JVM unit tests can lock the
 * schema/formatting contract and catch drift early.
 */

/** Derived bucket for a SOL countdown (critical when the engine flags it or <= 90 days remain). */
data class SolCountdownBucket(val key: String, val label: String)

/**
 * Map a SOL countdown DTO to its bucket. Mirrors the engine rule
 * (`critical` when `urgency == "critical"` or `days_remaining <= 90`,
 * otherwise `normal`).
 */
fun solCountdownToBucket(sol: SolCountdownDto?): SolCountdownBucket? {
    if (sol == null) return null
    val key = if (sol.urgency == "critical" || sol.daysRemaining <= 90) "critical" else "normal"
    return SolCountdownBucket(key, if (key == "critical") "Critical" else "Normal")
}

/** Immutable UI snapshot for a single evidence finding (citations and redaction flag preserved). */
data class EvidenceFindingUi(
    val id: String,
    val code: String,
    val severity: String,
    val summary: String,
    val billedCents: Long,
    val allowedCents: Long,
    val citations: List<String>,
    val redacted: Boolean,
)

/** Map an evidence finding DTO to its UI snapshot, preserving citations and the redaction flag. */
fun evidenceFindingToUi(finding: EvidenceFindingDto): EvidenceFindingUi = EvidenceFindingUi(
    id = finding.id,
    code = finding.code,
    severity = finding.severity,
    summary = finding.summary,
    billedCents = finding.billedCents,
    allowedCents = finding.allowedCents,
    citations = finding.citations,
    redacted = finding.redacted,
)

/**
 * Map an audit bundle (engine output) to the claim-audit UiState snapshot.
 *
 * For an `ok` bundle the state is rebuilt from the bundle: sol, findings,
 * and the finding matching [activeEvidenceId] (if any). For a non-ok
 * bundle the previous state is preserved and only [isLoading] is cleared
 * and [ClaimAuditUiState.errorMessage] is set from the bundle error.
 */
fun auditBundleToUiState(
    bundle: AuditBundleDto,
    previous: ClaimAuditUiState? = null,
    activeEvidenceId: String? = null,
): ClaimAuditUiState {
    if (bundle.status != "ok") {
        val base = previous ?: ClaimAuditUiState()
        return base.copy(
            isLoading = false,
            errorMessage = bundle.error?.message ?: "Audit failed",
        )
    }
    val active = bundle.findings.firstOrNull { it.id == activeEvidenceId }
    return ClaimAuditUiState(
        isLoading = false,
        sol = bundle.sol,
        findings = bundle.findings,
        activeEvidence = active,
        errorMessage = null,
    )
}
