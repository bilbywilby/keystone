package com.keystone.health.ui.m3

// Add-on 1: Dynamic "Audit-State" Theming
// The base palette comes from Material 3 dynamic color (Monet) in KeystoneTheme.
// This layers a small, status-specific tint on top. Color is never the only
// signal: AuditStateBadge always writes the state and shows an icon.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Info
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.unit.dp

@Composable
fun AuditStateTheme(
    state: AuditState,
    content: @Composable () -> Unit,
) {
    val base = MaterialTheme.colorScheme
    val scheme = when (state) {
        AuditState.IN_REVIEW -> base.copy(
            primary = Color(0xFF3F6382),
            onPrimary = Color(0xFFFFFFFF),
            primaryContainer = Color(0xFFD8E8F7),
            onPrimaryContainer = Color(0xFF1B3B54),
        )
        AuditState.ACTION_REQUIRED -> base.copy(
            primary = Color(0xFF8A4B00),
            onPrimary = Color(0xFFFFFFFF),
            primaryContainer = Color(0xFFFFE0BD),
            onPrimaryContainer = Color(0xFF5A2E00),
        )
        AuditState.VERIFIED -> base.copy(
            primary = Color(0xFF1E6B33),
            onPrimary = Color(0xFFFFFFFF),
            primaryContainer = Color(0xFFD9F2DD),
            onPrimaryContainer = Color(0xFF0B3D19),
        )
    }
    MaterialTheme(colorScheme = scheme, content = content)
}

@Composable
fun AuditStateBadge(
    state: AuditState,
    modifier: Modifier = Modifier,
) {
    val label = when (state) {
        AuditState.IN_REVIEW -> "In review"
        AuditState.ACTION_REQUIRED -> "Action required"
        AuditState.VERIFIED -> "Verified"
    }
    AssistChip(
        modifier = modifier.padding(end = 8.dp),
        onClick = {},
        label = { Text(label, maxLines = 1) },
        leadingIcon = { Icon(statusIcon(state), contentDescription = label) },
    )
}

private fun statusIcon(state: AuditState): ImageVector = when (state) {
    AuditState.IN_REVIEW -> Icons.Default.Info
    AuditState.ACTION_REQUIRED -> Icons.Default.Warning
    AuditState.VERIFIED -> Icons.Default.CheckCircle
}

@Composable
fun AuditStateLegend(modifier: Modifier = Modifier) {
    Row(modifier = modifier, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
        AuditState.values().forEach { AuditStateBadge(it) }
    }
}
