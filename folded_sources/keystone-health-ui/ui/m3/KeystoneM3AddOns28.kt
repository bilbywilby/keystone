package com.keystone.health.ui.m3

// Add-on 28: Insurer and Plan-Year Filters
// ExposedDropdownMenuBox keeps the chosen value visible in a read-only field.

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExposedDropdownMenuBox
import androidx.compose.material3.ExposedDropdownMenuDefaults
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun InsurerPlanYearFilter(
    insurers: List<String>,
    years: List<String>,
    selectedInsurer: String,
    selectedYear: String,
    onInsurerChange: (String) -> Unit,
    onYearChange: (String) -> Unit,
    modifier: Modifier = Modifier,
) {
    var insurerExpanded by remember { mutableStateOf(false) }
    var yearExpanded by remember { mutableStateOf(false) }

    Column(modifier = modifier.fillMaxWidth().padding(8.dp)) {
        ExposedDropdownMenuBox(
            expanded = insurerExpanded,
            onExpandedChange = { insurerExpanded = it },
        ) {
            OutlinedTextField(
                value = selectedInsurer,
                onValueChange = {},
                readOnly = true,
                label = { Text("Insurer") },
                trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = insurerExpanded) },
                modifier = Modifier.menuAnchor().fillMaxWidth(),
            )
            ExposedDropdownMenu(
                expanded = insurerExpanded,
                onDismissRequest = { insurerExpanded = false },
            ) {
                insurers.forEach { insurer ->
                    DropdownMenuItem(
                        text = { Text(insurer) },
                        onClick = { onInsurerChange(insurer); insurerExpanded = false },
                    )
                }
            }
        }

        ExposedDropdownMenuBox(
            expanded = yearExpanded,
            onExpandedChange = { yearExpanded = it },
            modifier = Modifier.padding(top = 8.dp),
        ) {
            OutlinedTextField(
                value = selectedYear,
                onValueChange = {},
                readOnly = true,
                label = { Text("Plan year") },
                trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = yearExpanded) },
                modifier = Modifier.menuAnchor().fillMaxWidth(),
            )
            ExposedDropdownMenu(
                expanded = yearExpanded,
                onDismissRequest = { yearExpanded = false },
            ) {
                years.forEach { year ->
                    DropdownMenuItem(
                        text = { Text(year) },
                        onClick = { onYearChange(year); yearExpanded = false },
                    )
                }
            }
        }
    }
}
