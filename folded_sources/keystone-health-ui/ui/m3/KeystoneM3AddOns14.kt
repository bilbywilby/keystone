package com.keystone.health.ui.m3

// Add-on 4: Card-Embedded Linear Progress Bars
// Each validation step is its own card. The percentage is written out so the
// progress indicator is never the only source of information.

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Schedule
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun AuditProgressCard(
    step: AuditStep,
    onMarkComplete: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val percent = (step.progress.coerceIn(0f, 1f) * 100).toInt()
    Card(
        modifier = modifier.fillMaxWidth().padding(vertical = 4.dp),
        elevation = CardDefaults.cardElevation(defaultElevation = 1.dp),
    ) {
        Column(modifier = Modifier.fillMaxWidth().padding(16.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(
                    imageVector = if (step.complete) Icons.Default.CheckCircle else Icons.Default.Schedule,
                    contentDescription = if (step.complete) "Complete" else "In progress",
                )
                Text(
                    step.title,
                    style = MaterialTheme.typography.titleMedium,
                    modifier = Modifier.padding(start = 8.dp),
                )
            }
            LinearProgressIndicator(
                progress = { step.progress.coerceIn(0f, 1f) },
                modifier = Modifier.fillMaxWidth().padding(top = 12.dp),
            )
            Text(
                text = "$percent% — ${if (step.complete) "Verified" else "Still checking"}",
                style = MaterialTheme.typography.bodySmall,
                modifier = Modifier.padding(top = 6.dp),
            )
            if (!step.complete) {
                Button(onClick = onMarkComplete, modifier = Modifier.padding(top = 8.dp)) {
                    Text("Mark complete")
                }
            }
        }
    }
}
