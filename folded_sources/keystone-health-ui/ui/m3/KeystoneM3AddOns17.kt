package com.keystone.health.ui.m3

// Add-on 7: Modal Navigation Drawer for Research Library
// State Laws → Insurance Acts → Patient Rights → FAQ live behind a drawer so
// the main screen stays clean. The drawer is reachable from any screen.

import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.MenuBook
import androidx.compose.material3.DrawerState
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.ModalDrawerSheet
import androidx.compose.material3.ModalNavigationDrawer
import androidx.compose.material3.NavigationDrawerItem
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Modifier
import kotlinx.coroutines.launch

private val researchTopics = listOf("State Laws", "Insurance Acts", "Patient Rights", "FAQ")

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ResearchLibraryDrawer(
    drawerState: DrawerState,
    selectedTopic: String,
    onTopicChange: (String) -> Unit,
    content: @Composable () -> Unit,
    modifier: Modifier = Modifier,
) {
    val scope = rememberCoroutineScope()
    ModalNavigationDrawer(
        modifier = modifier,
        drawerState = drawerState,
        drawerContent = {
            ModalDrawerSheet {
                Text("Research library", style = androidx.compose.material3.MaterialTheme.typography.titleLarge)
                researchTopics.forEach { topic ->
                    NavigationDrawerItem(
                        label = { Text(topic) },
                        selected = selectedTopic == topic,
                        icon = { Icon(Icons.Default.MenuBook, contentDescription = topic) },
                        onClick = {
                            onTopicChange(topic)
                            scope.launch { drawerState.close() }
                        },
                    )
                }
            }
        },
    ) {
        content()
    }
}
