package com.keystone.health.ui.m3

// Add-on 6: Appeal Letter Generator
// Filled text fields collect only what the patient chooses to enter. The
// extended FAB is the single, obvious export action.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Description
import androidx.compose.material3.ExtendedFloatingActionButton
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun AppealLetterGenerator(
    draft: AppealDraft,
    onDraftChange: (AppealDraft) -> Unit,
    onGenerate: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier = modifier.fillMaxWidth().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text("Build an appeal letter", style = MaterialTheme.typography.titleLarge)
        OutlinedTextField(
            value = draft.claimId,
            onValueChange = { onDraftChange(draft.copy(claimId = it)) },
            label = { Text("Claim number") },
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
        )
        OutlinedTextField(
            value = draft.denialReason,
            onValueChange = { onDraftChange(draft.copy(denialReason = it)) },
            label = { Text("Reason given for denial") },
            modifier = Modifier.fillMaxWidth(),
        )
        OutlinedTextField(
            value = draft.billedAmount,
            onValueChange = { onDraftChange(draft.copy(billedAmount = it)) },
            label = { Text("Amount billed (optional)") },
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
        )
        OutlinedTextField(
            value = draft.allowedAmount,
            onValueChange = { onDraftChange(draft.copy(allowedAmount = it)) },
            label = { Text("Amount allowed (optional)") },
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
        )
        Spacer(Modifier.height(4.dp))
        ExtendedFloatingActionButton(
            onClick = onGenerate,
            icon = { Icon(Icons.Default.Description, contentDescription = "Export letter") },
            text = { Text("Create appeal letter") },
        )
    }
}
