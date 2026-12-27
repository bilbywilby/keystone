package com.keystone.health.ui.m3

// Add-on 26: Appeal and Review Checklist
// Checkboxes with written status labels. A deadline is either user-entered or
// source-verified; the app never invents one.

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Checkbox
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun AppealReviewChecklist(
    requirements: List<AppealRequirement>,
    onToggle: (AppealRequirement) -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(modifier = modifier.fillMaxWidth().padding(8.dp)) {
        Text("Appeal checklist", style = MaterialTheme.typography.titleMedium)
        requirements.forEach { requirement ->
            Row(
                modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Checkbox(
                    checked = requirement.status == "done",
                    onCheckedChange = { onToggle(requirement) },
                )
                Column(Modifier.weight(1f)) {
                    Text(requirement.label, style = MaterialTheme.typography.bodyMedium)
                    Text(
                        text = when (requirement.status) {
                            "done" -> "Collected"
                            "needed" -> "Still needed"
                            else -> "Not found in the document"
                        },
                        style = MaterialTheme.typography.bodySmall,
                    )
                }
                Text(
                    text = if (requirement.sourceVerified) "Source-verified" else "User-entered",
                    style = MaterialTheme.typography.bodySmall,
                )
            }
        }
        Text("Confirm every deadline with an official source before relying on it.",
            style = MaterialTheme.typography.bodySmall)
    }
}
