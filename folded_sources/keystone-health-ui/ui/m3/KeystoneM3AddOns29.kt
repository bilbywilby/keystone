package com.keystone.health.ui.m3

// Add-on 29: Plain-Language Glossary with RichTooltip
// Long-press a highlighted term for a short plain-English definition and a
// route to the full glossary.

import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.RichTooltip
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TooltipBox
import androidx.compose.material3.TooltipDefaults
import androidx.compose.material3.rememberTooltipState
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextDecoration

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun GlossaryTermTooltip(
    term: GlossaryTerm,
    onOpenGlossary: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val tooltipState = rememberTooltipState(isPersistent = true)
    val positionProvider = TooltipDefaults.rememberRichTooltipPositionProvider()

    TooltipBox(
        modifier = modifier,
        positionProvider = positionProvider,
        state = tooltipState,
        tooltip = {
            RichTooltip(
                title = { Text(term.term, style = MaterialTheme.typography.titleSmall) },
                text = { Text(term.plainDefinition, style = MaterialTheme.typography.bodyMedium) },
                action = { TextButton(onClick = onOpenGlossary) { Text("Full glossary") } },
            )
        },
    ) {
        Text(
            text = term.term,
            style = MaterialTheme.typography.bodyMedium,
            textDecoration = TextDecoration.Underline,
        )
    }
}
