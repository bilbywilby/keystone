package com.keystone.health.ui.m3

// Add-on 36: Research Results with Source Type and Last-Updated Date
// Every result states what kind of source it is and when that source was last
// updated. An empty result set is labelled "not found in the loaded sources" —
// never "not covered". The written label and icon accompany any status color.

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Description
import androidx.compose.material.icons.outlined.Gavel
import androidx.compose.material.icons.outlined.Public
import androidx.compose.material3.AssistChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.ListItem
import androidx.compose.material3.ListItemDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp

private fun sourceTypeIcon(sourceType: String): ImageVector = when (sourceType) {
    "statute" -> Icons.Outlined.Gavel
    "regulation" -> Icons.Outlined.Public
    else -> Icons.Outlined.Description
}

private fun sourceTypeLabel(sourceType: String): String = when (sourceType) {
    "statute" -> "State statute"
    "regulation" -> "Regulation"
    "policy" -> "Plan policy document"
    "guidance" -> "Official guidance"
    else -> sourceType.replaceFirstChar { it.uppercase() }
}

@Composable
fun ResearchResultsList(
    query: String,
    hits: List<ResearchHit>,
    onOpenHit: (ResearchHit) -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(modifier = modifier.fillMaxWidth().padding(8.dp)) {
        Text(
            text = if (query.isBlank()) "Research results" else "Research results for \"$query\"",
            style = MaterialTheme.typography.titleMedium,
        )
        Text(
            text = "Each result shows its source type and last-updated date.",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )

        if (hits.isEmpty()) {
            Text(
                text = "Not found in the loaded sources",
                style = MaterialTheme.typography.titleSmall,
                modifier = Modifier.padding(top = 12.dp),
            )
            Text(
                text = "This is not the same as \"not covered\". Ask your plan for the exact policy clause in effect on the service date.",
                style = MaterialTheme.typography.bodyMedium,
            )
            return
        }

        hits.forEachIndexed { index, hit ->
            if (index > 0) {
                HorizontalDivider(
                    color = MaterialTheme.colorScheme.outlineVariant,
                    modifier = Modifier.padding(horizontal = 16.dp),
                )
            }
            ListItem(
                headlineContent = { Text(hit.title) },
                supportingContent = {
                    Text(
                        text = "Source type: ${sourceTypeLabel(hit.sourceType)} • Last updated: ${hit.lastUpdated}",
                        style = MaterialTheme.typography.bodySmall,
                    )
                },
                leadingContent = {
                    Icon(
                        imageVector = sourceTypeIcon(hit.sourceType),
                        contentDescription = sourceTypeLabel(hit.sourceType),
                        tint = MaterialTheme.colorScheme.primary,
                    )
                },
                trailingContent = {
                    AssistChip(
                        onClick = { onOpenHit(hit) },
                        label = { Text("Open source") },
                    )
                },
                colors = ListItemDefaults.colors(containerColor = Color.Transparent),
                modifier = Modifier
                    .fillMaxWidth()
                    .clickable { onOpenHit(hit) }
                    .semantics {
                        contentDescription = "${hit.title}. ${sourceTypeLabel(hit.sourceType)}. Last updated ${hit.lastUpdated}. Open source."
                    },
            )
        }
    }
}
