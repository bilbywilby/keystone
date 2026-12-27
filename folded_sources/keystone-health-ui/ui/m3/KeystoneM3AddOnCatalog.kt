package com.keystone.health.ui.m3

// A single, reachable screen that demonstrates every Material 3 add-on with
// local demo data. All data is sample text; nothing leaves the device.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Menu
import androidx.compose.material3.Button
import androidx.compose.material3.DrawerValue
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.rememberDrawerState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch

private val demoSteps = listOf(
    "Identify the error", "Attach evidence", "Check the citation", "Review and send",
)

private val demoEvents = listOf(
    ClaimEvent("1", "Jan 4, 2026", "Claim submitted", "submitted"),
    ClaimEvent("2", "Jan 19, 2026", "Denial letter received", "denied"),
    ClaimEvent("3", "Feb 2, 2026", "Policy cross-reference", "under_audit"),
    ClaimEvent("4", "Feb 9, 2026", "Appeal packet assembled", "resolved"),
)

private val demoEvidence = listOf(
    EvidenceItem("e1", "Denial letter", "Correspondence", "Keep the original envelope.", "Jan 19, 2026"),
    EvidenceItem("e2", "Office visit note", "Medical", "Documents the service provided.", "Jan 6, 2026"),
    EvidenceItem("e3", "Itemized bill", "Billing", "Shows the billed amount.", "Jan 12, 2026"),
)

private val demoPosts = listOf(
    HackPost("h1", "Ask for the policy version", "Request the exact clause in effect on the service date.", 42, "Feb 1, 2026"),
    HackPost("h2", "Save every portal screenshot", "Keep a dated copy of each submission confirmation.", 28, "Jan 24, 2026"),
)

private val demoClause = PolicyClause(
    id = "pa-law-1",
    title = "Claim denial notice requirements",
    summary = "A denial notice should identify the reason and the applicable policy provision.",
    fullText = "Sample research text only. Replace this with a verified statutory excerpt before release. Always show the source, publication date, and a link to the full document.",
    source = "Sample statute record",
    published = "Jan 1, 2026",
    excerpt = "The notice shall state the specific reason for the adverse determination.",
    documentUrl = "",
)

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun KeystoneM3AddOnCatalog(modifier: Modifier = Modifier) {
    var auditState by remember { mutableStateOf(AuditState.IN_REVIEW) }
    var section by remember { mutableStateOf(ResearchSection.CLAIMS) }
    var category by remember { mutableStateOf("All") }
    var query by remember { mutableStateOf("") }
    var searchExpanded by remember { mutableStateOf(false) }
    var senior by remember { mutableStateOf(false) }
    var draft by remember { mutableStateOf(AppealDraft()) }
    var disputeStep by remember { mutableStateOf(0) }
    var journeyStep by remember { mutableStateOf(0) }
    var sortBy by remember { mutableStateOf("Top") }
    var encrypted by remember { mutableStateOf(true) }
    var syncEnabled by remember { mutableStateOf(false) }
    var offline by remember { mutableStateOf(false) }
    var syncing by remember { mutableStateOf(false) }
    var activeTags by remember { mutableStateOf(setOf<String>()) }
    var railDestination by remember { mutableStateOf(RailDestination.DASHBOARD) }
    var contextAction by remember { mutableStateOf(ContextAction.START_NEW_AUDIT) }
    var topic by remember { mutableStateOf("State Laws") }
    var sheetOpen by remember { mutableStateOf(false) }
    var sheetExpanded by remember { mutableStateOf(false) }
    var note by remember { mutableStateOf("") }
    var progress by remember { mutableStateOf(0.25f) }

    val drawerState = rememberDrawerState(DrawerValue.Closed)
    val scope = rememberCoroutineScope()

    ResearchLibraryDrawer(
        drawerState = drawerState,
        selectedTopic = topic,
        onTopicChange = { topic = it },
        content = {
            Column(
                modifier = modifier
                    .fillMaxSize()
                    .verticalScroll(rememberScrollState())
                    .padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp),
            ) {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    IconButton(onClick = { scope.launch { drawerState.open() } }) {
                        Icon(Icons.Default.Menu, contentDescription = "Open research library")
                    }
                    Text("Material 3 add-ons", style = MaterialTheme.typography.headlineSmall)
                }

                AuditStateLegend()
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    AuditState.values().forEach { option ->
                        FilterChip(
                            selected = auditState == option,
                            onClick = { auditState = option },
                            label = { Text(option.name.replace('_', ' ')) },
                        )
                    }
                }
                AuditStateTheme(auditState) {
                    Text("Audit state: ${auditState.name.replace('_', ' ')} (shown with text and icon)")
                }

                SegmentedCommandBar(selected = section, onSectionChange = { section = it })
                SectionCaption(section)

                ComparativeAnalysisPane(
                    policyText = demoClause.summary,
                    claimSummary = "Sample claim: service billed at $900, allowed at $520, paid at $0.",
                )

                ClaimDisputeWizard(
                    steps = demoSteps,
                    currentStep = disputeStep,
                    onStepChange = { disputeStep = it },
                    onComplete = {},
                )

                EvidenceVault(
                    items = demoEvidence,
                    selectedCategory = category,
                    onCategoryChange = { category = it },
                    onSelect = {},
                    onDelete = {},
                )

                PaLawQuickReferenceSearch(
                    query = query,
                    onQueryChange = { query = it },
                    suggestions = listOf("Recent claims", "Formulary lookup", "Statute § 123"),
                    onSearch = {},
                    onSuggestion = { query = it },
                )

                SeniorModeToggle(enabled = senior, onToggle = { senior = !senior })

                AppealLetterGenerator(
                    draft = draft,
                    onDraftChange = { draft = it },
                    onGenerate = {},
                )

                AuditLifecycleTimeline(events = demoEvents)

                InsuranceHacksFeed(
                    posts = demoPosts,
                    sortBy = sortBy,
                    onSortChange = { sortBy = it },
                    onUpvote = {},
                )

                PrivacyEncryptionDashboard(
                    encrypted = encrypted,
                    syncEnabled = syncEnabled,
                    onToggleEncryption = { encrypted = !encrypted },
                    onToggleSync = { syncEnabled = !syncEnabled },
                )

                OfflineFirstSyncBanner(
                    isOffline = offline,
                    isSyncing = syncing,
                    onSyncNow = { offline = false; syncing = true },
                )
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Button(onClick = { offline = !offline }) { Text("Toggle offline") }
                    Button(onClick = { syncing = !syncing }) { Text("Toggle syncing") }
                }

                ResearchFilterChips(
                    activeTags = activeTags,
                    onToggle = { tag ->
                        activeTags = if (activeTags.contains(tag)) activeTags - tag else activeTags + tag
                    },
                    onReset = { activeTags = emptySet() },
                    modifier = Modifier.fillMaxWidth(),
                )

                KeystoneResearchSearchBar(
                    query = query,
                    onQueryChange = { query = it },
                    onSearch = {},
                    suggestions = listOf("Recent claims", "Formulary lookup", "Statute § 123"),
                    expanded = searchExpanded,
                    onExpandedChange = { searchExpanded = it },
                )

                AuditJourneyStepper(
                    steps = demoSteps,
                    currentStep = journeyStep,
                    onStepChange = { journeyStep = it },
                )

                KeystoneNavigationRail(
                    selected = railDestination,
                    onSelect = { railDestination = it },
                )

                ContextAwareExtendedFab(
                    action = contextAction,
                    onClick = {
                        contextAction = when (contextAction) {
                            ContextAction.FLAG_ISSUE -> ContextAction.ADD_EVIDENCE
                            ContextAction.ADD_EVIDENCE -> ContextAction.START_NEW_AUDIT
                            ContextAction.START_NEW_AUDIT -> ContextAction.FLAG_ISSUE
                        }
                    },
                )

                AuditProgressCard(
                    step = AuditStep("formulary", "Drug-formulary check", progress, progress >= 1f),
                    onMarkComplete = { progress = 1f },
                )

                Button(onClick = { sheetOpen = true }) { Text("Open policy clause sheet") }
                if (sheetOpen) {
                    PolicyExplorerSheet(
                        clause = demoClause,
                        onDismiss = { sheetOpen = false },
                        note = note,
                        onNoteChange = { note = it },
                        expanded = sheetExpanded,
                        onExpandedChange = { sheetExpanded = it },
                    )
                }
            }
        },
    )
}
