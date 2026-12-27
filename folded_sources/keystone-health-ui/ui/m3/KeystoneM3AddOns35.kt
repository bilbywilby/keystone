package com.keystone.health.ui.m3

// Add-on 35: Adaptive Home Dashboard
// Cards reflow from one column on phones to a row on larger screens.

import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun AdaptiveHomeDashboard(
    claimCount: Int,
    appealCount: Int,
    upcomingDeadlines: Int,
    onOpenClaims: () -> Unit,
    onOpenResearch: () -> Unit,
    modifier: Modifier = Modifier,
) {
    BoxWithConstraints(modifier = modifier.fillMaxWidth().padding(8.dp)) {
        val wide = maxWidth >= 600.dp

        @Composable
        fun Metric(title: String, value: String, onClick: () -> Unit, cardModifier: Modifier) {
            Card(
                modifier = cardModifier.padding(4.dp),
                elevation = CardDefaults.cardElevation(defaultElevation = 1.dp),
                onClick = onClick,
            ) {
                Column(Modifier.fillMaxWidth().padding(16.dp)) {
                    Text(value, style = MaterialTheme.typography.headlineSmall)
                    Text(title, style = MaterialTheme.typography.bodyMedium)
                }
            }
        }

        if (wide) {
            Row(modifier = Modifier.fillMaxWidth()) {
                Metric("Claims", claimCount.toString(), onOpenClaims, Modifier.weight(1f))
                Metric("Appeals", appealCount.toString(), onOpenResearch, Modifier.weight(1f))
                Metric("Deadlines", upcomingDeadlines.toString(), onOpenClaims, Modifier.weight(1f))
            }
        } else {
            Column(modifier = Modifier.fillMaxWidth()) {
                Metric("Claims", claimCount.toString(), onOpenClaims, Modifier.fillMaxWidth())
                Metric("Appeals", appealCount.toString(), onOpenResearch, Modifier.fillMaxWidth())
                Metric("Deadlines", upcomingDeadlines.toString(), onOpenClaims, Modifier.fillMaxWidth())
            }
        }
    }
}
