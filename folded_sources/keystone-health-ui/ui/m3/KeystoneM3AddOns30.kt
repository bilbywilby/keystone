package com.keystone.health.ui.m3

// Add-on 30: Appeal Deadline Tracker
// The date is entered by the user from the denial letter. Remaining days appear
// in a Badge on the navigation item. The rule itself must be source-verified.

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Event
import androidx.compose.material3.Badge
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.Button
import androidx.compose.material3.DatePicker
import androidx.compose.material3.DatePickerDialog
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberDatePickerState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AppealDeadlineTracker(
    daysRemaining: Int?,
    onPickDate: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(modifier = modifier.fillMaxWidth().padding(8.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            BadgedBox(badge = {
                if (daysRemaining != null) {
                    Badge { Text(if (daysRemaining < 0) "Overdue" else "$daysRemaining d") }
                }
            }) {
                IconButton(onClick = onPickDate) {
                    Icon(Icons.Default.Event, contentDescription = "Set denial letter date")
                }
            }
            Text(
                text = if (daysRemaining == null) "No denial date entered"
                else if (daysRemaining < 0) "Deadline passed — check with an official source"
                else "$daysRemaining days shown from the date you entered",
                style = MaterialTheme.typography.bodyMedium,
                modifier = Modifier.padding(start = 8.dp),
            )
        }
        Text("Deadline rules depend on plan type. Verify with an official source.",
            style = MaterialTheme.typography.bodySmall)
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DenialDatePicker(
    onDateChosen: (Long) -> Unit,
    onDismiss: () -> Unit,
) {
    val state = rememberDatePickerState()
    DatePickerDialog(
        onDismissRequest = onDismiss,
        confirmButton = {
            TextButton(onClick = {
                state.selectedDateMillis?.let(onDateChosen)
                onDismiss()
            }) { Text("Use this date") }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Cancel") } },
    ) {
        DatePicker(state = state)
    }
}
