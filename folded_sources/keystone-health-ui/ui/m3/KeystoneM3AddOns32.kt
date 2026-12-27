package com.keystone.health.ui.m3

// Add-on 32: Confirmation Dialog Before Submitting an Appeal
// Summarizes the irreversible details once more: deadline, evidence, claim.

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.BasicAlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AppealConfirmationDialog(
    claimNumber: String,
    deadlineText: String,
    evidenceCount: Int,
    onConfirm: () -> Unit,
    onDismiss: () -> Unit,
) {
    BasicAlertDialog(onDismissRequest = onDismiss) {
        Surface(shape = MaterialTheme.shapes.large, tonalElevation = 6.dp) {
            Column(modifier = Modifier.padding(24.dp)) {
                Text("Submit this appeal?", style = MaterialTheme.typography.headlineSmall)
                Text("Claim: $claimNumber", style = MaterialTheme.typography.bodyMedium,
                    modifier = Modifier.padding(top = 12.dp))
                Text("Deadline shown: $deadlineText", style = MaterialTheme.typography.bodyMedium)
                Text("Evidence attached: $evidenceCount item(s)", style = MaterialTheme.typography.bodyMedium)
                Text("After sending, you cannot easily undo it. Check the details above.",
                    style = MaterialTheme.typography.bodySmall, modifier = Modifier.padding(top = 8.dp))
                Row(modifier = Modifier.padding(top = 20.dp)) {
                    TextButton(onClick = onDismiss) { Text("Go back") }
                    Button(onClick = onConfirm, modifier = Modifier.padding(start = 8.dp)) { Text("Submit") }
                }
            }
        }
    }
}
