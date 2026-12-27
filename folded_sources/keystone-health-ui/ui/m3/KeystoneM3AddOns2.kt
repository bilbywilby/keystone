package com.keystone.health.ui.m3

// Add-on 2: The "Claim Dispute" Wizard
// A guided stepper: one decision at a time, with visible progress and a
// plain-language label for every step. No legal conclusion is presented.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.RadioButtonUnchecked
import androidx.compose.material3.Button
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedCard
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun ClaimDisputeWizard(
    steps: List<String>,
    currentStep: Int,
    onStepChange: (Int) -> Unit,
    onComplete: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val safeStep = currentStep.coerceIn(0, (steps.size - 1).coerceAtLeast(0))
    val progress = if (steps.isEmpty()) 0f else (safeStep + 1).toFloat() / steps.size

    Column(
        modifier = modifier.fillMaxWidth().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text(
            text = if (steps.isEmpty()) "No dispute steps available" else "Step ${safeStep + 1} of ${steps.size}",
            style = MaterialTheme.typography.titleMedium,
        )
        LinearProgressIndicator(progress = { progress }, modifier = Modifier.fillMaxWidth())

        steps.forEachIndexed { index, label ->
            OutlinedCard(
                modifier = Modifier.fillMaxWidth(),
                elevation = CardDefaults.cardElevation(defaultElevation = 1.dp),
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth().padding(12.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    Icon(
                        imageVector = if (index <= safeStep) Icons.Default.CheckCircle
                        else Icons.Default.RadioButtonUnchecked,
                        contentDescription = if (index <= safeStep) "Step started" else "Step not started",
                    )
                    Text(text = label, style = MaterialTheme.typography.bodyLarge, modifier = Modifier.weight(1f))
                    if (index == safeStep) {
                        Button(onClick = { if (index == steps.lastIndex) onComplete() else onStepChange(index + 1) }) {
                            Text(if (index == steps.lastIndex) "Finish" else "Next")
                        }
                    }
                }
            }
        }
        Spacer(Modifier.height(4.dp))
        Text(
            text = "Deadlines depend on your plan. Confirm them with an official source before sending.",
            style = MaterialTheme.typography.bodySmall,
        )
    }
}
