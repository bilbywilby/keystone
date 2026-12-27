package com.keystone.health.ui.m3

// Add-on 8: Crowdsourced "Insurance Hacks" Feed
// Community strategies are clearly labelled as unaffiliated tips. Upvotes
// surface popular items but never replace an official source.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ThumbUp
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun InsuranceHacksFeed(
    posts: List<HackPost>,
    sortBy: String,
    onSortChange: (String) -> Unit,
    onUpvote: (HackPost) -> Unit,
    modifier: Modifier = Modifier,
) {
    val visible = if (sortBy == "Newest") posts.sortedByDescending { it.date }
    else posts.sortedByDescending { it.upvotes }

    Column(modifier = modifier.fillMaxWidth().padding(8.dp)) {
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            listOf("Top", "Newest").forEach { option ->
                FilterChip(
                    selected = sortBy == option,
                    onClick = { onSortChange(option) },
                    label = { Text(option) },
                )
            }
        }
        Text(
            "Community tips are not legal or coverage advice. Verify against your plan documents.",
            style = MaterialTheme.typography.bodySmall,
        )
        Column(verticalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.padding(top = 8.dp)) {
            visible.take(4).forEach { post ->
                ElevatedCard(modifier = Modifier.fillMaxWidth()) {
                    Row(modifier = Modifier.fillMaxWidth().padding(12.dp)) {
                        Column(Modifier.weight(1f)) {
                            Text(post.title, style = MaterialTheme.typography.titleSmall)
                            Text(post.summary, style = MaterialTheme.typography.bodyMedium)
                            Text(post.date, style = MaterialTheme.typography.bodySmall)
                        }
                        IconButton(onClick = { onUpvote(post) }) {
                            Icon(Icons.Default.ThumbUp, contentDescription = "Upvote ${post.title}")
                        }
                    }
                }
            }
        }
    }
}
