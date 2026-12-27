package com.keystone.health.ui.m3

// Add-on 3: Bottom-Sheet Policy Explorer
// Collapsed: short summary. Expanded: full text, excerpt, and a note field.
// The sheet keeps the user in context instead of replacing the screen.

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PolicyExplorerSheet(
    clause: PolicyClause?,
    onDismiss: () -> Unit,
    note: String,
    onNoteChange: (String) -> Unit,
    expanded: Boolean,
    onExpandedChange: (Boolean) -> Unit,
) {
    if (clause == null) return
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = !expanded)

    ModalBottomSheet(onDismissRequest = onDismiss, sheetState = sheetState) {
        Column(modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 8.dp)) {
            Text(clause.title, style = MaterialTheme.typography.headlineSmall)
            Text("${clause.source} · Published ${clause.published}", style = MaterialTheme.typography.bodySmall)
            Text(
                text = if (expanded) clause.fullText else clause.summary,
                style = MaterialTheme.typography.bodyMedium,
                modifier = Modifier.padding(top = 12.dp),
            )
            if (expanded) {
                Text("Relevant excerpt", style = MaterialTheme.typography.titleSmall, modifier = Modifier.padding(top = 12.dp))
                Text("“${clause.excerpt}”", style = MaterialTheme.typography.bodyMedium)
                OutlinedTextField(
                    value = note,
                    onValueChange = onNoteChange,
                    label = { Text("Add research note") },
                    modifier = Modifier.fillMaxWidth().padding(top = 12.dp),
                )
            }
            TextButton(onClick = { onExpandedChange(!expanded) }) {
                Text(if (expanded) "Show summary only" else "Read full clause")
            }
            TextButton(onClick = onDismiss) { Text("Close") }
        }
    }
}
