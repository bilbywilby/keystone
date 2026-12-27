package com.keystone.health.ui.m3

// Add-on 31: Document Comparison with PrimaryTabRow
// Tabs suit three closely related documents better than a bottom bar.

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.PrimaryTabRow
import androidx.compose.material3.Tab
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun DocumentTabViewer(
    documents: List<Pair<String, String>>,
    selectedTab: Int,
    onTabChange: (Int) -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(modifier = modifier.fillMaxWidth()) {
        if (documents.isEmpty()) {
            Text("No documents to compare", style = MaterialTheme.typography.bodyMedium)
            return
        }
        val safeTab = selectedTab.coerceIn(0, documents.lastIndex)
        PrimaryTabRow(selectedTabIndex = safeTab) {
            documents.forEachIndexed { index, document ->
                Tab(
                    selected = safeTab == index,
                    onClick = { onTabChange(index) },
                    text = { Text(document.first, maxLines = 1) },
                )
            }
        }
        Text(
            text = documents[safeTab].second,
            style = MaterialTheme.typography.bodyMedium,
            modifier = Modifier.fillMaxWidth().padding(16.dp),
        )
    }
}
