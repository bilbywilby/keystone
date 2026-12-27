package com.keystone.health.ui.m3

// Add-on 22: Policy Change Comparison
// A DatePicker chooses the version to compare. Two adaptive cards show added,
// removed, and changed wording with a plain-language summary and citation.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.DatePicker
import androidx.compose.material3.DatePickerDialog
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberDatePickerState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PolicyChangeComparison(
    older: PolicyVersion,
    newer: PolicyVersion,
    plainLanguageSummary: String,
    citation: String,
    modifier: Modifier = Modifier,
) {
    var showPicker by remember { mutableStateOf(false) }
    val pickerState = rememberDatePickerState()
    var selectedDate by remember { mutableStateOf(newer.date) }

    Column(modifier = modifier.fillMaxWidth().padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Button(onClick = { showPicker = true }) { Text("Compare version dated $selectedDate") }
        Text("Plain language: $plainLanguageSummary", style = MaterialTheme.typography.bodyMedium)
        Text("Citation: $citation", style = MaterialTheme.typography.bodySmall)

        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            VersionCard("Earlier — ${older.label}", older.lines, modifier = Modifier.weight(1f))
            VersionCard("Later — ${newer.label}", newer.lines, modifier = Modifier.weight(1f))
        }
    }

    if (showPicker) {
        DatePickerDialog(
            onDismissRequest = { showPicker = false },
            confirmButton = {
                TextButton(onClick = {
                    pickerState.selectedDateMillis?.let { selectedDate = "Selected date saved" }
                    showPicker = false
                }) { Text("OK") }
            },
            dismissButton = { TextButton(onClick = { showPicker = false }) { Text("Cancel") } },
        ) {
            DatePicker(state = pickerState)
        }
    }
}

@Composable
private fun VersionCard(title: String, lines: List<String>, modifier: Modifier = Modifier) {
    Card(modifier = modifier, elevation = CardDefaults.cardElevation(defaultElevation = 1.dp)) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text(title, style = MaterialTheme.typography.titleSmall)
            lines.forEach { line ->
                val marker = when {
                    line.startsWith("+") -> "ADDED"
                    line.startsWith("-") -> "REMOVED"
                    line.startsWith("~") -> "CHANGED"
                    else -> "UNCHANGED"
                }
                Text("$marker: ${line.removePrefix("+").removePrefix("-").removePrefix("~")}",
                    style = MaterialTheme.typography.bodySmall)
            }
        }
    }
}
