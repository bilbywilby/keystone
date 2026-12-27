package com.keystone.health.ui.m3

// Add-on 23: Plain-Language Policy Reader
// A short explanation sits beside the original passage. Expanding the card
// reveals the exact source passage that supports the explanation.

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ExpandLess
import androidx.compose.material.icons.filled.ExpandMore
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun PlainLanguagePolicyReader(
    originalText: String,
    plainExplanation: String,
    supportingPassage: String,
    sourceLabel: String,
    expanded: Boolean,
    onToggleExpanded: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Card(
        modifier = modifier.fillMaxWidth().padding(vertical = 4.dp),
        elevation = CardDefaults.cardElevation(defaultElevation = 1.dp),
    ) {
        Column(Modifier.fillMaxWidth().padding(16.dp)) {
            Row(modifier = Modifier.fillMaxWidth()) {
                Column(Modifier.weight(1f)) {
                    Text("In plain language", style = MaterialTheme.typography.titleSmall)
                    Text(plainExplanation, style = MaterialTheme.typography.bodyMedium)
                    Text("Original: $originalText", style = MaterialTheme.typography.bodySmall,
                        modifier = Modifier.padding(top = 8.dp))
                }
                IconButton(onClick = onToggleExpanded) {
                    Icon(
                        imageVector = if (expanded) Icons.Default.ExpandLess else Icons.Default.ExpandMore,
                        contentDescription = if (expanded) "Hide source passage" else "Show source passage",
                    )
                }
            }
            if (expanded) {
                Text("Supporting passage", style = MaterialTheme.typography.titleSmall,
                    modifier = Modifier.padding(top = 8.dp))
                Text("“$supportingPassage” — $sourceLabel", style = MaterialTheme.typography.bodySmall)
            }
            TextButton(onClick = onToggleExpanded) {
                Text(if (expanded) "Show less" else "See the source passage")
            }
        }
    }
}
