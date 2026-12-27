package com.keystone.health.ui.m3

// Add-on 34: Undo for Accidental Deletions
// A Snackbar with Undo replaces a confirmation dialog, keeping the flow fast.

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Close
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Snackbar
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun UndoDeleteSnackbar(
    itemLabel: String,
    visible: Boolean,
    onUndo: () -> Unit,
    onDismiss: () -> Unit,
    modifier: Modifier = Modifier,
) {
    if (!visible) return
    Column(modifier = modifier.fillMaxWidth().padding(8.dp)) {
        Snackbar(
            action = { TextButton(onClick = onUndo) { Text("Undo") } },
            dismissAction = {
                IconButton(onClick = onDismiss) {
                    Icon(Icons.Default.Close, contentDescription = "Dismiss")
                }
            },
        ) {
            Text("$itemLabel removed — tap Undo to restore it")
        }
    }
}
