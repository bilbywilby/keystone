package com.keystone.health.ui.m3

// Add-on 5: Accessibility-First "Senior" Mode
// One-tap, always-labelled toggle. The state is carried by text and an icon as
// well as a switch, so it is never communicated by color alone.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.Column
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Accessibility
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun SeniorModeToggle(
    enabled: Boolean,
    onToggle: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Surface(
        modifier = modifier.fillMaxWidth().padding(8.dp),
        tonalElevation = 1.dp,
        shape = MaterialTheme.shapes.medium,
    ) {
        Row(
            modifier = Modifier.fillMaxWidth().padding(16.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Icon(
                imageVector = Icons.Default.Accessibility,
                contentDescription = if (enabled) "Senior mode is on" else "Senior mode is off",
            )
            Column(Modifier.weight(1f)) {
                Text(
                    text = if (enabled) "Senior mode: ON" else "Senior mode: OFF",
                    style = MaterialTheme.typography.titleMedium,
                )
                Text(
                    text = "Larger text, stronger contrast, simpler wording",
                    style = MaterialTheme.typography.bodySmall,
                )
            }
            Switch(
                checked = enabled,
                onCheckedChange = { onToggle() },
                modifier = Modifier.padding(start = 8.dp),
            )
        }
    }
}
