package com.keystone.health.ui.m3

// Shared, UI-only models for the Material 3 add-ons. No protected health
// information is stored here: every value is a label or a display string that
// has already been sanitized by the Python audit core.

enum class AuditState {
    IN_REVIEW,
    ACTION_REQUIRED,
    VERIFIED,
}

enum class ResearchSection(val label: String) {
    CLAIMS("Claims"),
    POLICY_RESEARCH("Policy Research"),
    AUDIT_HISTORY("Audit History"),
}

enum class ContextAction(val label: String) {
    FLAG_ISSUE("Flag Issue"),
    ADD_EVIDENCE("Add Evidence"),
    START_NEW_AUDIT("Start New Audit"),
}

data class PolicyClause(
    val id: String,
    val title: String,
    val summary: String,
    val fullText: String,
    val source: String,
    val published: String,
    val excerpt: String,
    val documentUrl: String,
)

data class AuditStep(
    val id: String,
    val title: String,
    val progress: Float,
    val complete: Boolean,
)

data class EvidenceItem(
    val id: String,
    val title: String,
    val category: String,
    val note: String,
    val timestamp: String,
)

data class ClaimEvent(
    val id: String,
    val date: String,
    val title: String,
    val status: String,
)

data class HackPost(
    val id: String,
    val title: String,
    val summary: String,
    val upvotes: Int,
    val date: String,
)

data class AppealDraft(
    val claimId: String = "",
    val denialReason: String = "",
    val billedAmount: String = "",
    val allowedAmount: String = "",
)

data class ResearchHit(
    val id: String,
    val title: String,
    val sourceType: String,
    val lastUpdated: String,
)

data class SourceCitation(
    val title: String,
    val source: String,
    val published: String,
    val excerpt: String,
    val summary: String,
    val fullDocumentLabel: String,
)

data class PolicyVersion(
    val label: String,
    val date: String,
    val lines: List<String>,
)

data class GlossaryTerm(
    val term: String,
    val plainDefinition: String,
    val fullDefinition: String,
)

data class AppealRequirement(
    val id: String,
    val label: String,
    val status: String,
    val sourceVerified: Boolean,
)

data class PlanBenefit(
    val name: String,
    val planA: String,
    val planB: String,
)
