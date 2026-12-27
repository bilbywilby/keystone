package com.keystone.health.ui.m3

// Add-on 8: Filter Chips for Quick Tagging
// Chips show their state with a checkmark icon and text, not only with color.
// Reset is one tap.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.RestartAlt
import androidx.compose.material3.AssistChip
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

private val researchTags = listOf("#Denied", "#Pending", "#HighPriority", "#AppealReady")

@Composable
fun ResearchFilterChips(
    activeTags: Set<String>,
    onToggle: (String) -> Unit,
    onReset: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Row(
        modifier = modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        researchTags.forEach { tag ->
            FilterChip(
                selected = activeTags.contains(tag),
                onClick = { onToggle(tag) },
                label = { Text(tag, maxLines = 1) },
                leadingIcon = if (activeTags.contains(tag)) {
                    { Icon(Icons.Default.Check, contentDescription = "Filter active") }
                } else null,
            )
        }
        AssistChip(
            onClick = onReset,
            label = { Text("Reset", maxLines = 1) },
            leadingIcon = { Icon(Icons.Default.RestartAlt, contentDescription = "Reset filters") },
        )
    }
}
