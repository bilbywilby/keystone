package com.keystone.health.ui.m3

// Add-on 10: Offline-First Sync Banners
// A single banner explains connectivity and offers one retry action. The
// message always names the state in words, with the icon as reinforcement.

import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CloudOff
import androidx.compose.material.icons.filled.Sync
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun OfflineFirstSyncBanner(
    isOffline: Boolean,
    isSyncing: Boolean,
    onSyncNow: () -> Unit,
    modifier: Modifier = Modifier,
) {
    if (!isOffline && !isSyncing) return

    Surface(
        modifier = modifier.fillMaxWidth().padding(8.dp),
        shape = MaterialTheme.shapes.medium,
        tonalElevation = 1.dp,
    ) {
        Row(
            modifier = Modifier.fillMaxWidth().padding(12.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Icon(
                imageVector = if (isOffline) Icons.Default.CloudOff else Icons.Default.Sync,
                contentDescription = if (isOffline) "Offline" else "Syncing",
            )
            Text(
                text = when {
                    isOffline -> "Offline — saved work stays on this device"
                    isSyncing -> "Syncing pseudonymized records…"
                    else -> "Ready"
                },
                style = MaterialTheme.typography.bodyMedium,
                modifier = Modifier.weight(1f).padding(start = 12.dp),
            )
            if (isOffline) {
                TextButton(onClick = onSyncNow) { Text("Retry") }
            }
        }
    }
}
