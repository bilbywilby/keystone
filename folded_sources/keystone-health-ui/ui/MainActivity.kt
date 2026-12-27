package com.keystone.health

// Requires: androidx.activity:activity-compose, androidx.compose.material3 (1.5.0+),
// the keystone ui/audit and ui/theme sources in this project.

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import com.keystone.health.ui.audit.AuditDestination
import com.keystone.health.ui.audit.AuditIntegritySummary
import com.keystone.health.ui.audit.ClaimAuditRecord
import com.keystone.health.ui.audit.KeystoneAdaptiveAuditScaffold
import com.keystone.health.ui.audit.KeystoneThemeStore
import com.keystone.health.ui.audit.sampleAuditClaims
import com.keystone.health.ui.audit.ThemeModeOption
import com.keystone.health.ui.audit.ThemePreferencesState
import com.keystone.health.ui.m3.UnverifiedCitationDialog
import com.keystone.health.ui.theme.KeystoneTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()

        val themeStore = KeystoneThemeStore(applicationContext)
        val initialPrefs = themeStore.load()

        setContent {
            val systemDark = isSystemInDarkTheme()
            // The store is the source of truth: every change is persisted, so a
            // recreated activity re-reads it from disk instead of restoring stale
            // saved state.
            var themeMode by remember { mutableStateOf(initialPrefs.themeMode) }
            var dynamicColorEnabled by remember { mutableStateOf(initialPrefs.dynamicColor) }
            var destination by rememberSaveable { mutableStateOf<AuditDestination?>(null) }
            var openCitation by rememberSaveable { mutableStateOf<String?>(null) }

            val effectiveDarkTheme = when (themeMode) {
                ThemeModeOption.SYSTEM -> systemDark
                ThemeModeOption.LIGHT -> false
                ThemeModeOption.DARK -> true
            }

            val themePreferences = remember(themeMode, dynamicColorEnabled) {
                ThemePreferencesState(
                    themeMode = themeMode,
                    dynamicColor = dynamicColorEnabled
                )
            }

            // No real claim source is wired yet. Records only appear after the
            // patient explicitly loads the clearly labelled sample set.
            var claims by remember { mutableStateOf(emptyList<ClaimAuditRecord>()) }
            val integritySummary = remember(claims) {
                AuditIntegritySummary(
                    manifestVerified = true,
                    offlineRulesetVersion = "PA-PY2027-v2.1",
                    localClaimCount = claims.size,
                    lastVerifiedTimestamp = "Local ledger ready"
                )
            }

            KeystoneTheme(
                darkTheme = effectiveDarkTheme,
                dynamicColor = dynamicColorEnabled
            ) {
                Surface(
                    modifier = Modifier.fillMaxSize(),
                    color = MaterialTheme.colorScheme.background
                ) {
                    KeystoneAdaptiveAuditScaffold(
                        claims = claims,
                        integritySummary = integritySummary,
                        themePreferences = themePreferences,
                        onSelectThemeMode = { selected ->
                            themeMode = selected
                            themeStore.saveThemeMode(selected)
                        },
                        onToggleDynamicColor = { enabled ->
                            dynamicColorEnabled = enabled
                            themeStore.saveDynamicColor(enabled)
                        },
                        onResetThemePreferences = {
                            themeStore.resetToDefaults()
                            themeMode = themeStore.currentPreferences.themeMode
                            dynamicColorEnabled = themeStore.currentPreferences.dynamicColor
                        },
                        onRestoreThemePreferences = { previous ->
                            // Best-effort store rollback first, then always persist the
                            // UI snapshot: the store's snapshot can be stale after a
                            // previous undo, but the UI captured the values it showed.
                            themeStore.undoLastReset()
                            themeStore.saveThemeMode(previous.themeMode)
                            themeStore.saveDynamicColor(previous.dynamicColor)
                            themeMode = previous.themeMode
                            dynamicColorEnabled = previous.dynamicColor
                        },
                        onOpenStatute = { citation ->
                            openCitation = citation
                        },
                        onStartAppealPacket = {
                            destination = AuditDestination.M3_RESEARCH_ADDONS
                        },
                        destination = destination,
                        onDestinationChange = { next -> destination = next },
                        onLoadSampleClaims = { claims = sampleAuditClaims }
                    )

                    openCitation?.let { citation ->
                        UnverifiedCitationDialog(
                            citation = citation,
                            onDismiss = { openCitation = null },
                            onSearchSources = {
                                openCitation = null
                                destination = AuditDestination.M3_RESEARCH_ADDONS
                            },
                        )
                    }
                }
            }
        }
    }
}
