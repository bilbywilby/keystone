package com.keystone.health.ui.m3

// Add-on 25: Guided Coverage Research
// Short question flow with segmented buttons, radio buttons, and progress.
// Each step names the source it uses and makes no guarantee of coverage.

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.RadioButton
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

private val researchStages = listOf("Service", "Policy", "Documents")

@Composable
fun GuidedCoverageResearch(
    stage: Int,
    onStageChange: (Int) -> Unit,
    options: List<String>,
    selectedOption: Int,
    onOptionChange: (Int) -> Unit,
    sourceLabel: String,
    modifier: Modifier = Modifier,
) {
    val safeStage = stage.coerceIn(0, researchStages.lastIndex)

    Column(modifier = modifier.fillMaxWidth().padding(16.dp)) {
        SingleChoiceSegmentedButtonRow(modifier = Modifier.fillMaxWidth()) {
            researchStages.forEachIndexed { index, label ->
                SegmentedButton(
                    selected = safeStage == index,
                    onClick = { onStageChange(index) },
                    shape = SegmentedButtonDefaults.itemShape(index, researchStages.size),
                    label = { Text(label) },
                )
            }
        }
        LinearProgressIndicator(
            progress = { (safeStage + 1).toFloat() / researchStages.size },
            modifier = Modifier.fillMaxWidth().padding(top = 12.dp),
        )
        Text("Question ${safeStage + 1} of ${researchStages.size}", style = MaterialTheme.typography.titleSmall,
            modifier = Modifier.padding(top = 12.dp))
        options.forEachIndexed { index, option ->
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                RadioButton(selected = selectedOption == index, onClick = { onOptionChange(index) })
                Text(option, style = MaterialTheme.typography.bodyMedium)
            }
        }
        Text("Uses source: $sourceLabel", style = MaterialTheme.typography.bodySmall)
        Text("Research guidance only — no guarantee of coverage.", style = MaterialTheme.typography.bodySmall)
        if (safeStage < researchStages.lastIndex) {
            Button(onClick = { onStageChange(safeStage + 1) }, modifier = Modifier.padding(top = 8.dp)) {
                Text("Next question")
            }
        }
    }
}
