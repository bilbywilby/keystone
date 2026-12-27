package com.keystone.health.ui.m3

// Add-on 24: "What changed?" alerts
// A badge counts new/updated sources. A dismissible snackbar shows the date
// and source of every update; following a topic is an explicit action.

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Notifications
import androidx.compose.material3.Badge
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Snackbar
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun WhatsChangedAlerts(
    updateCount: Int,
    updateLine: String,
    visible: Boolean,
    onOpenUpdates: () -> Unit,
    onDismiss: () -> Unit,
    onFollowTopic: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(modifier = modifier.fillMaxWidth().padding(8.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.fillMaxWidth()) {
            BadgedBox(badge = {
                if (updateCount > 0) Badge { Text(updateCount.toString()) }
            }) {
                IconButton(onClick = onOpenUpdates) {
                    Icon(Icons.Default.Notifications, contentDescription = "$updateCount source updates")
                }
            }
            Text("Source updates: $updateCount", style = MaterialTheme.typography.titleSmall,
                modifier = Modifier.padding(start = 8.dp))
        }
        if (visible && updateCount > 0) {
            Snackbar(
                modifier = Modifier.padding(top = 8.dp),
                action = { TextButton(onClick = onFollowTopic) { Text("Follow topic") } },
                dismissAction = {
                    IconButton(onClick = onDismiss) {
                        Icon(Icons.Default.Close, contentDescription = "Dismiss update alert")
                    }
                },
            ) {
                Text(updateLine)
            }
        }
    }
}
