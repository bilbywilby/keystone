package com.keystone.health.ui.m3

// Add-on 33: Accessibility Settings
// Text scale, plain-language wording, and high contrast are easy to find and
// change. Every value is written out next to its control.

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Slider
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun AccessibilitySettings(
    textScale: Float,
    onTextScaleChange: (Float) -> Unit,
    plainLanguage: Boolean,
    onPlainLanguageChange: (Boolean) -> Unit,
    highContrast: Boolean,
    onHighContrastChange: (Boolean) -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(modifier = modifier.fillMaxWidth().padding(16.dp)) {
        Text("Accessibility", style = MaterialTheme.typography.titleLarge)
        Text("Text size: ${String.format("%.1f", textScale)}x", style = MaterialTheme.typography.bodyMedium)
        Slider(
            value = textScale,
            onValueChange = onTextScaleChange,
            valueRange = 1.0f..2.0f,
            steps = 4,
            modifier = Modifier.fillMaxWidth(),
        )
        SettingSwitch("Plain-language mode", "Shorter sentences and simpler words", plainLanguage, onPlainLanguageChange)
        SettingSwitch("High contrast", "Stronger text and outline contrast", highContrast, onHighContrastChange)
    }
}

@Composable
private fun SettingSwitch(
    title: String,
    description: String,
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit,
) {
    Row(
        modifier = Modifier.fillMaxWidth().padding(vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(Modifier.weight(1f)) {
            Text(title, style = MaterialTheme.typography.titleSmall)
            Text(description, style = MaterialTheme.typography.bodySmall)
        }
        Switch(checked = checked, onCheckedChange = onCheckedChange)
    }
}
