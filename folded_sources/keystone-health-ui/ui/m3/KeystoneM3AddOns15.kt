package com.keystone.health.ui.m3

// Add-on 5: Navigation Rail for Tablet/Foldables
// Shortcuts stay visible on large screens while the main pane remains dense.

import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.HelpOutline
import androidx.compose.material.icons.filled.MenuBook
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.SpaceDashboard
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationRail
import androidx.compose.material3.NavigationRailItem
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector

enum class RailDestination(val label: String, val icon: ImageVector) {
    DASHBOARD("Dashboard", Icons.Default.SpaceDashboard),
    LIBRARY("Library", Icons.Default.MenuBook),
    SETTINGS("Settings", Icons.Default.Settings),
    SUPPORT("Support", Icons.Default.HelpOutline),
}

@Composable
fun KeystoneNavigationRail(
    selected: RailDestination,
    onSelect: (RailDestination) -> Unit,
    modifier: Modifier = Modifier,
) {
    NavigationRail(modifier = modifier) {
        RailDestination.values().forEach { destination ->
            NavigationRailItem(
                selected = selected == destination,
                onClick = { onSelect(destination) },
                icon = { Icon(destination.icon, contentDescription = destination.label) },
                label = { Text(destination.label, maxLines = 1) },
            )
        }
    }
}
