package com.keystone.health.ui.m3

// Add-on 6: Context-Aware Extended FAB
// One prominent action per screen. The label and icon both change, so the
// action remains understandable without relying on color or position alone.

import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Flag
import androidx.compose.material.icons.filled.NoteAdd
import androidx.compose.material3.ExtendedFloatingActionButton
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector

@Composable
fun ContextAwareExtendedFab(
    action: ContextAction,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    ExtendedFloatingActionButton(
        modifier = modifier,
        onClick = onClick,
        icon = { Icon(actionIcon(action), contentDescription = action.label) },
        text = { Text(action.label, maxLines = 1) },
    )
}

private fun actionIcon(action: ContextAction): ImageVector = when (action) {
    ContextAction.FLAG_ISSUE -> Icons.Default.Flag
    ContextAction.ADD_EVIDENCE -> Icons.Default.Add
    ContextAction.START_NEW_AUDIT -> Icons.Default.NoteAdd
}
