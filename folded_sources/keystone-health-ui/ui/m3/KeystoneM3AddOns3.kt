package com.keystone.health.ui.m3

// Add-on 3: Evidence Vault with Outlined Cards
// Filter chips keep the document set manageable; every card shows its source
// category and timestamp so the patient can find the original item quickly.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.DeleteOutline
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedCard
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

private val evidenceCategories = listOf("All", "Medical", "Billing", "Correspondence")

@Composable
fun EvidenceVault(
    items: List<EvidenceItem>,
    selectedCategory: String,
    onCategoryChange: (String) -> Unit,
    onSelect: (EvidenceItem) -> Unit,
    onDelete: (EvidenceItem) -> Unit,
    modifier: Modifier = Modifier,
) {
    val visible = if (selectedCategory == "All") items
    else items.filter { it.category == selectedCategory }

    Column(modifier = modifier.fillMaxWidth().padding(8.dp)) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            evidenceCategories.forEach { category ->
                FilterChip(
                    selected = selectedCategory == category,
                    onClick = { onCategoryChange(category) },
                    label = { Text(category, maxLines = 1) },
                )
            }
        }

        Column(
            modifier = Modifier.fillMaxWidth().padding(top = 8.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            visible.take(6).forEach { item ->
                OutlinedCard(
                    modifier = Modifier.fillMaxWidth(),
                    elevation = CardDefaults.cardElevation(defaultElevation = 1.dp),
                    onClick = { onSelect(item) },
                ) {
                    Row(
                        modifier = Modifier.fillMaxWidth().padding(12.dp),
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        Column(Modifier.weight(1f)) {
                            Text(item.title, style = MaterialTheme.typography.titleSmall)
                            Text("${item.category} · ${item.timestamp}", style = MaterialTheme.typography.bodySmall)
                            Text(item.note, style = MaterialTheme.typography.bodyMedium)
                        }
                        IconButton(onClick = { onDelete(item) }) {
                            Icon(Icons.Default.DeleteOutline, contentDescription = "Delete ${item.title}")
                        }
                    }
                }
            }
        }
    }
}
