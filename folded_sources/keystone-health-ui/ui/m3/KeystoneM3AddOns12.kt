package com.keystone.health.ui.m3

// Add-on 2: Segmented Command Bar
// A single inline row keeps the three core sections in view at all times.

import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Folder
import androidx.compose.material.icons.filled.History
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector

@Composable
fun SegmentedCommandBar(
    selected: ResearchSection,
    onSectionChange: (ResearchSection) -> Unit,
    modifier: Modifier = Modifier,
) {
    val sections = ResearchSection.values()
    SingleChoiceSegmentedButtonRow(modifier = modifier.fillMaxWidth()) {
        sections.forEachIndexed { index, section ->
            SegmentedButton(
                selected = selected == section,
                onClick = { onSectionChange(section) },
                shape = SegmentedButtonDefaults.itemShape(index = index, count = sections.size),
                icon = { Icon(sectionIcon(section), contentDescription = section.label) },
                label = { Text(section.label, maxLines = 1) },
            )
        }
    }
}

private fun sectionIcon(section: ResearchSection): ImageVector = when (section) {
    ResearchSection.CLAIMS -> Icons.Default.Folder
    ResearchSection.POLICY_RESEARCH -> Icons.Default.Search
    ResearchSection.AUDIT_HISTORY -> Icons.Default.History
}

@Composable
fun SectionCaption(section: ResearchSection) {
    Text(
        text = when (section) {
            ResearchSection.CLAIMS -> "Claims you entered on this device"
            ResearchSection.POLICY_RESEARCH -> "Public sources, with dates and citations"
            ResearchSection.AUDIT_HISTORY -> "Local audit runs and their results"
        },
        style = MaterialTheme.typography.bodySmall,
    )
}
