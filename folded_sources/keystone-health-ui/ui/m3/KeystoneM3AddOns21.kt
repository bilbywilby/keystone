package com.keystone.health.ui.m3

// Add-on 21: Source and Citation Drawer
// Tapping a coverage statement opens a sheet that keeps the original source,
// publication date, excerpt, and full-document route visible with the summary.

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Text
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SourceCitationSheet(
    citation: SourceCitation?,
    onDismiss: () -> Unit,
    onOpenFullDocument: (String) -> Unit,
) {
    if (citation == null) return
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)

    ModalBottomSheet(onDismissRequest = onDismiss, sheetState = sheetState) {
        Column(modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 8.dp)) {
            Text(citation.title, style = MaterialTheme.typography.headlineSmall)
            Text("Source: ${citation.source}", style = MaterialTheme.typography.bodySmall)
            Text("Published: ${citation.published}", style = MaterialTheme.typography.bodySmall)
            Text("Summary", style = MaterialTheme.typography.titleSmall, modifier = Modifier.padding(top = 12.dp))
            Text(citation.summary, style = MaterialTheme.typography.bodyMedium)
            Text("Original excerpt", style = MaterialTheme.typography.titleSmall, modifier = Modifier.padding(top = 12.dp))
            Text("“${citation.excerpt}”", style = MaterialTheme.typography.bodyMedium)
            Button(
                onClick = { onOpenFullDocument(citation.fullDocumentLabel) },
                modifier = Modifier.padding(top = 16.dp),
            ) {
                Text("Open full document")
            }
        }
    }
}
