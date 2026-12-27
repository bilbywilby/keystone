package com.keystone.health.ui.m3

// Second reachable catalog: research, deadlines, document comparison, and
// accessibility add-ons. Sample data only; no real claim information.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

private val citation = SourceCitation(
    title = "Coverage statement about prior authorization",
    source = "Sample PA rule record",
    published = "Jan 1, 2026",
    excerpt = "A request shall be reviewed within the time frame set by the plan contract.",
    summary = "The plan describes a review window; it does not guarantee approval.",
    fullDocumentLabel = "Full rule record",
)

private val olderVersion = PolicyVersion("2024", "Jan 1, 2024", listOf("= Notice is sent by mail", "- Review within 30 days"))
private val newerVersion = PolicyVersion("2026", "Jan 1, 2026", listOf("= Notice is sent by mail", "+ Notice is also sent by email", "~ Review within 15 days"))

private val requirements = listOf(
    AppealRequirement("a", "Denial letter", "done", true),
    AppealRequirement("b", "Itemized bill", "needed", false),
    AppealRequirement("c", "Appeal deadline", "needed", false),
)

private val benefits = listOf(
    PlanBenefit("Deductible", "$1,500", "$2,000"),
    PlanBenefit("Office visit", "$30 copay", "not_found"),
    PlanBenefit("Imaging", "not_found", "not_covered"),
)

private val demoResearchHits = listOf(
    ResearchHit("r1", "Prior authorization notice requirement", "statute", "Jan 1, 2026"),
    ResearchHit("r2", "Appeal review timeframe", "regulation", "Dec 15, 2025"),
    ResearchHit("r3", "Model policy — prior authorization", "policy", "Oct 3, 2025"),
)

@Composable
fun KeystoneM3AddOnCatalogExtra(modifier: Modifier = Modifier) {
    var citationOpen by remember { mutableStateOf(false) }
    var readerExpanded by remember { mutableStateOf(false) }
    var alertVisible by remember { mutableStateOf(true) }
    var stage by remember { mutableStateOf(0) }
    var option by remember { mutableStateOf(0) }
    var checkedRequirements by remember { mutableStateOf(setOf<String>()) }
    var selectedPlan by remember { mutableStateOf("Plan A") }
    var insurer by remember { mutableStateOf("Sample Insurer") }
    var year by remember { mutableStateOf("2026") }
    var deadlineDays by remember { mutableStateOf<Int?>(12) }
    var showDatePicker by remember { mutableStateOf(false) }
    var selectedTab by remember { mutableStateOf(0) }
    var confirmOpen by remember { mutableStateOf(false) }
    var textScale by remember { mutableStateOf(1.0f) }
    var plainLanguage by remember { mutableStateOf(true) }
    var highContrast by remember { mutableStateOf(false) }
    var undoVisible by remember { mutableStateOf(false) }
    var selectedHit by remember { mutableStateOf<ResearchHit?>(null) }

    Column(
        modifier = modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp),
    ) {
        Text("Research and document add-ons", style = MaterialTheme.typography.headlineSmall)

        Button(onClick = { citationOpen = true }) { Text("Open source and citation sheet") }
        if (citationOpen) {
            SourceCitationSheet(citation, onDismiss = { citationOpen = false }, onOpenFullDocument = {})
        }

        ResearchResultsList(
            query = "prior authorization",
            hits = demoResearchHits,
            onOpenHit = { selectedHit = it },
        )
        if (selectedHit != null) {
            val hit = selectedHit!!
            SourceCitationSheet(
                citation = SourceCitation(
                    title = hit.title,
                    source = "Source type: ${hit.sourceType}",
                    published = hit.lastUpdated,
                    excerpt = "Sample excerpt — replace with a verified quotation from the source.",
                    summary = "Sample research result. Confirm the current version with the insurer.",
                    fullDocumentLabel = "Full ${hit.sourceType} document",
                ),
                onDismiss = { selectedHit = null },
                onOpenFullDocument = {},
            )
        }

        PolicyChangeComparison(
            older = olderVersion,
            newer = newerVersion,
            plainLanguageSummary = "The later version adds email notice and shortens review to 15 days.",
            citation = "Sample rule record, Jan 1, 2026",
        )

        PlainLanguagePolicyReader(
            originalText = "Review within 15 days of receipt.",
            plainExplanation = "The plan says it will look at the request within 15 days.",
            supportingPassage = "A request shall be reviewed within 15 days of receipt.",
            sourceLabel = citation.source,
            expanded = readerExpanded,
            onToggleExpanded = { readerExpanded = !readerExpanded },
        )

        WhatsChangedAlerts(
            updateCount = 1,
            updateLine = "Updated Jan 1, 2026 — source: ${citation.source}",
            visible = alertVisible,
            onOpenUpdates = {},
            onDismiss = { alertVisible = false },
            onFollowTopic = {},
        )

        GuidedCoverageResearch(
            stage = stage,
            onStageChange = { stage = it },
            options = listOf("Office visit", "Imaging", "Prescription"),
            selectedOption = option,
            onOptionChange = { option = it },
            sourceLabel = citation.source,
        )

        AppealReviewChecklist(
            requirements = requirements.map { it.copy(status = if (checkedRequirements.contains(it.id)) "done" else it.status) },
            onToggle = { requirement ->
                checkedRequirements = if (checkedRequirements.contains(requirement.id)) {
                    checkedRequirements - requirement.id
                } else {
                    checkedRequirements + requirement.id
                }
            },
        )

        PlanComparisonWorkspace(
            benefits = benefits,
            planAName = "Plan A",
            planBName = "Plan B",
            selectedPlan = selectedPlan,
            onSelectPlan = { selectedPlan = it },
        )

        InsurerPlanYearFilter(
            insurers = listOf("Sample Insurer", "Another Insurer"),
            years = listOf("2025", "2026"),
            selectedInsurer = insurer,
            selectedYear = year,
            onInsurerChange = { insurer = it },
            onYearChange = { year = it },
        )

        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            GlossaryTermTooltip(
                term = GlossaryTerm("prior authorization", "Permission a plan may require before a service.", "Long glossary entry."),
                onOpenGlossary = {},
            )
            Text("Long-press the underlined term", style = MaterialTheme.typography.bodySmall)
        }

        AppealDeadlineTracker(
            daysRemaining = deadlineDays,
            onPickDate = { showDatePicker = true },
        )
        if (showDatePicker) {
            DenialDatePicker(
                onDateChosen = { deadlineDays = 10 },
                onDismiss = { showDatePicker = false },
            )
        }

        DocumentTabViewer(
            documents = listOf("EOB" to "Explanation of benefits sample text", "Denial" to "Denial letter sample text", "Policy" to "Policy clause sample text"),
            selectedTab = selectedTab,
            onTabChange = { selectedTab = it },
        )

        Button(onClick = { confirmOpen = true }) { Text("Review before submitting") }
        if (confirmOpen) {
            AppealConfirmationDialog(
                claimNumber = "SAMPLE-001",
                deadlineText = "$deadlineDays days (verify with your plan)",
                evidenceCount = requirements.size,
                onConfirm = { confirmOpen = false },
                onDismiss = { confirmOpen = false },
            )
        }

        AccessibilitySettings(
            textScale = textScale,
            onTextScaleChange = { textScale = it },
            plainLanguage = plainLanguage,
            onPlainLanguageChange = { plainLanguage = it },
            highContrast = highContrast,
            onHighContrastChange = { highContrast = it },
        )

        Button(onClick = { undoVisible = true }) { Text("Delete sample note") }
        UndoDeleteSnackbar(
            itemLabel = "Sample note",
            visible = undoVisible,
            onUndo = { undoVisible = false },
            onDismiss = { undoVisible = false },
        )

        AdaptiveHomeDashboard(
            claimCount = 3,
            appealCount = 1,
            upcomingDeadlines = 1,
            onOpenClaims = {},
            onOpenResearch = {},
        )
    }
}
