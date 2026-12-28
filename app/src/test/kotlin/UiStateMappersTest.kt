import com.keystone.health.claimaudit.AuditBundleDto
import com.keystone.health.claimaudit.AuditErrorDto
import com.keystone.health.claimaudit.ClaimAuditUiState
import com.keystone.health.claimaudit.EvidenceFindingDto
import com.keystone.health.claimaudit.EvidenceFindingUi
import com.keystone.health.claimaudit.SolCountdownDto
import com.keystone.health.claimaudit.auditBundleToUiState
import com.keystone.health.claimaudit.evidenceFindingToUi
import com.keystone.health.claimaudit.solCountdownToBucket
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

private fun solDto(daysRemaining: Int, urgency: String) = SolCountdownDto(
    statute = "42 Pa.C.S. § 5525(a)",
    serviceDate = "2026-01-01",
    deadlineDate = "2029-01-01",
    daysRemaining = daysRemaining,
    urgency = urgency,
)

private fun findingDto(id: String) = EvidenceFindingDto(
    id = id,
    code = "CARC-45",
    severity = "info",
    summary = "Contractual obligation adjustment",
    billedCents = 25000,
    allowedCents = 18000,
    citations = listOf("45 CFR 149", "EOB-LINE-2"),
    redacted = true,
)

class UiStateMappersTest {

    @Test
    fun `solCountdownToBucket is critical at or below 90 days`() {
        val bucket = solCountdownToBucket(solDto(daysRemaining = 90, urgency = "normal"))
        assertEquals("critical", bucket?.key)
        assertEquals("Critical", bucket?.label)
    }

    @Test
    fun `solCountdownToBucket is critical when engine flags urgency`() {
        val bucket = solCountdownToBucket(solDto(daysRemaining = 1000, urgency = "critical"))
        assertEquals("critical", bucket?.key)
    }

    @Test
    fun `solCountdownToBucket is normal above the threshold`() {
        val bucket = solCountdownToBucket(solDto(daysRemaining = 91, urgency = "normal"))
        assertEquals("normal", bucket?.key)
        assertEquals("Normal", bucket?.label)
    }

    @Test
    fun `solCountdownToBucket is null without a sol`() {
        assertNull(solCountdownToBucket(null))
    }

    @Test
    fun `evidenceFindingToUi preserves citations and redaction flag`() {
        val ui: EvidenceFindingUi = evidenceFindingToUi(findingDto("F-01"))
        assertEquals("F-01", ui.id)
        assertEquals(listOf("45 CFR 149", "EOB-LINE-2"), ui.citations)
        assertEquals(true, ui.redacted)
        assertEquals(25000L, ui.billedCents)
        assertEquals(18000L, ui.allowedCents)
    }

    @Test
    fun `auditBundleToUiState maps ok bundle and selects active evidence by id`() {
        val bundle = AuditBundleDto(
            schemaVersion = 1,
            claimId = "CLM-2026-0001",
            generatedAtUtc = "2026-12-25T16:28:00Z",
            status = "ok",
            sol = solDto(daysRemaining = 1536, urgency = "normal"),
            findings = listOf(findingDto("F-01"), findingDto("F-02")),
            error = null,
        )
        val ui = auditBundleToUiState(bundle)
        assertEquals(false, ui.isLoading)
        assertEquals(bundle.sol, ui.sol)
        assertEquals(listOf(findingDto("F-01"), findingDto("F-02")), ui.findings)
        assertNull(ui.activeEvidence)
        assertNull(ui.errorMessage)

        val uiWithActive = auditBundleToUiState(bundle, activeEvidenceId = "F-01")
        assertEquals("F-01", uiWithActive.activeEvidence?.id)
    }

    @Test
    fun `auditBundleToUiState error bundle keeps previous state and sets errorMessage`() {
        val previous = ClaimAuditUiState(
            isLoading = true,
            sol = solDto(daysRemaining = 5, urgency = "critical"),
            findings = listOf(findingDto("F-01")),
            activeEvidence = null,
            errorMessage = null,
        )
        val errorBundle = AuditBundleDto(
            schemaVersion = 1,
            claimId = "CLM-2026-0001",
            generatedAtUtc = "2026-12-25T16:28:00Z",
            status = "error",
            sol = null,
            findings = emptyList(),
            error = AuditErrorDto(code = "SCHEMA_MISMATCH", message = "Unsupported request schema_version"),
        )
        val ui = auditBundleToUiState(errorBundle, previous = previous)
        assertEquals(false, ui.isLoading)
        assertEquals("Unsupported request schema_version", ui.errorMessage)
        assertEquals(previous.sol, ui.sol)
        assertEquals(previous.findings, ui.findings)
    }

    @Test
    fun `auditBundleToUiState error bundle without previous yields empty state with error`() {
        val errorBundle = AuditBundleDto(
            schemaVersion = 1,
            claimId = "CLM-2026-0001",
            generatedAtUtc = "2026-12-25T16:28:00Z",
            status = "error",
            sol = null,
            findings = emptyList(),
            error = AuditErrorDto(code = "SCHEMA_MISMATCH", message = "boom"),
        )
        val ui = auditBundleToUiState(errorBundle)
        assertEquals(false, ui.isLoading)
        assertEquals("boom", ui.errorMessage)
        assertNull(ui.sol)
        assertEquals(emptyList<EvidenceFindingDto>(), ui.findings)
    }
}
