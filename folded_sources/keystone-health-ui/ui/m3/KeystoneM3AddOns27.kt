package com.keystone.health.ui.m3

// Add-on 27: Plan Comparison Workspace
// Selectable cards on phones; side-by-side on larger screens. "Not found in
// document" is deliberately different from "Not covered".

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun PlanComparisonWorkspace(
    benefits: List<PlanBenefit>,
    planAName: String,
    planBName: String,
    selectedPlan: String,
    onSelectPlan: (String) -> Unit,
    modifier: Modifier = Modifier,
) {
    BoxWithConstraints(modifier = modifier.fillMaxWidth().padding(8.dp)) {
        val sideBySide = maxWidth >= 600.dp

        @Composable
        fun PlanCard(title: String) {
            Card(
                modifier = if (sideBySide) Modifier.fillMaxWidth() else Modifier.fillMaxWidth().padding(bottom = 8.dp),
                elevation = CardDefaults.cardElevation(defaultElevation = 1.dp),
            ) {
                Column(Modifier.padding(12.dp)) {
                    Text(title, style = MaterialTheme.typography.titleMedium)
                    benefits.forEach { benefit ->
                        val value = if (title == planAName) benefit.planA else benefit.planB
                        Text(benefit.name, style = MaterialTheme.typography.bodySmall)
                        Text(describeValue(value), style = MaterialTheme.typography.bodyMedium)
                    }
                }
            }
        }

        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            FilterChip(selected = selectedPlan == planAName, onClick = { onSelectPlan(planAName) },
                label = { Text(planAName) })
            FilterChip(selected = selectedPlan == planBName, onClick = { onSelectPlan(planBName) },
                label = { Text(planBName) })
        }

        if (sideBySide) {
            Row(modifier = Modifier.fillMaxWidth().padding(top = 8.dp)) {
                Column(Modifier.weight(1f)) { PlanCard(planAName) }
                Column(Modifier.weight(1f)) { PlanCard(planBName) }
            }
        } else {
            Column(modifier = Modifier.fillMaxWidth().padding(top = 8.dp)) {
                PlanCard(planAName)
                PlanCard(planBName)
            }
        }
    }
}

private fun describeValue(value: String): String = when (value) {
    "not_found" -> "Not found in the document"
    "not_covered" -> "Not covered"
    "" -> "No value entered"
    else -> value
}
