package com.keystone.health.ui.m3

// Add-on 1: Comparative Analysis Split-Pane
// On tablets/foldables the policy and the claim appear side by side; on phones
// they stack in the same reading order, so nothing is hidden.

import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedCard
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun ComparativeAnalysisPane(
    policyText: String,
    claimSummary: String,
    modifier: Modifier = Modifier,
    onOpenPolicy: () -> Unit = {},
    onOpenClaim: () -> Unit = {},
) {
    BoxWithConstraints(modifier = modifier.fillMaxWidth()) {
        val sideBySide = maxWidth >= 600.dp

        @Composable
        fun Pane(title: String, body: String, paneModifier: Modifier, action: () -> Unit) {
            OutlinedCard(
                modifier = paneModifier,
                elevation = CardDefaults.cardElevation(defaultElevation = 1.dp),
            ) {
                Column(Modifier.padding(16.dp)) {
                    Text(text = title, style = MaterialTheme.typography.titleMedium)
                    Spacer(Modifier.height(8.dp))
                    Text(text = body, style = MaterialTheme.typography.bodyMedium)
                    Spacer(Modifier.height(8.dp))
                    TextButton(onClick = action) { Text("Open full view") }
                }
            }
        }

        if (sideBySide) {
            Row(modifier = Modifier.fillMaxWidth()) {
                Pane("Policy language", policyText, Modifier.weight(0.6f), onOpenPolicy)
                Pane("Claim summary", claimSummary, Modifier.weight(0.4f), onOpenClaim)
            }
        } else {
            Column(modifier = Modifier.fillMaxWidth()) {
                Pane("Policy language", policyText, Modifier.fillMaxWidth(), onOpenPolicy)
                Spacer(Modifier.height(12.dp))
                Pane("Claim summary", claimSummary, Modifier.fillMaxWidth(), onOpenClaim)
            }
        }
    }
}
