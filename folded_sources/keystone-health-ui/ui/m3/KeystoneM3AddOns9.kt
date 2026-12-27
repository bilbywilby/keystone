package com.keystone.health.ui.m3

// Add-on 9: Privacy & Encryption Dashboard
// Every switch has a written status next to it. Encryption and sync are
// independent controls; turning sync off never implies data was deleted.

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CloudOff
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.ListItem
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedCard
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun PrivacyEncryptionDashboard(
    encrypted: Boolean,
    syncEnabled: Boolean,
    onToggleEncryption: () -> Unit,
    onToggleSync: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(modifier = modifier.fillMaxWidth().padding(16.dp)) {
        Text("Privacy and offline data", style = MaterialTheme.typography.titleLarge)
        OutlinedCard(
            modifier = Modifier.fillMaxWidth().padding(top = 12.dp),
            elevation = CardDefaults.cardElevation(defaultElevation = 1.dp),
        ) {
            ListItem(
                headlineContent = { Text(if (encrypted) "Local data encrypted" else "Local data not encrypted") },
                supportingContent = { Text("Encryption protects data stored on this device.") },
                leadingContent = {
                    Icon(
                        Icons.Default.Lock,
                        contentDescription = if (encrypted) "Encryption on" else "Encryption off",
                    )
                },
                trailingContent = {
                    Switch(
                        checked = encrypted,
                        onCheckedChange = { onToggleEncryption() },
                    )
                },
            )
            ListItem(
                headlineContent = { Text(if (syncEnabled) "Sync enabled" else "Sync paused") },
                supportingContent = { Text("Syncing shares only pseudonymized records.") },
                leadingContent = {
                    Icon(
                        Icons.Default.CloudOff,
                        contentDescription = if (syncEnabled) "Sync on" else "Sync paused",
                    )
                },
                trailingContent = {
                    Switch(
                        checked = syncEnabled,
                        onCheckedChange = { onToggleSync() },
                    )
                },
            )
        }
    }
}
