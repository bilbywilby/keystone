package com.keystone.health.ui.m3

// Add-on 7: Audit Lifecycle Timeline
// A vertical, text-labelled history. Icons repeat the status in a non-color
// way, and every entry keeps its own date.

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Gavel
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.Send
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.unit.dp

@Composable
fun AuditLifecycleTimeline(
    events: List<ClaimEvent>,
    modifier: Modifier = Modifier,
) {
    Column(modifier = modifier.fillMaxWidth().padding(8.dp)) {
        events.forEach { event ->
            Row(
                modifier = Modifier.fillMaxWidth().padding(vertical = 10.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Icon(
                    imageVector = statusIcon(event.status),
                    contentDescription = event.status.replace('_', ' '),
                )
                Column(modifier = Modifier.padding(start = 12.dp)) {
                    Text(event.title, style = MaterialTheme.typography.titleSmall)
                    Text(event.date, style = MaterialTheme.typography.bodySmall)
                    Text(event.status.replace('_', ' '), style = MaterialTheme.typography.bodySmall)
                }
            }
            HorizontalDivider()
        }
    }
}

private fun statusIcon(status: String): ImageVector = when (status) {
    "submitted" -> Icons.Default.Send
    "denied" -> Icons.Default.Gavel
    "under_audit" -> Icons.Default.Search
    "resolved" -> Icons.Default.CheckCircle
    else -> Icons.Default.Search
}
