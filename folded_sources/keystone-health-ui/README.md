# Keystone Health

Free and open-source research and audit companion for Pennsylvania health-insurance patients.

The Android app is Jetpack Compose + Material 3. The audit math lives in pure Python 3.12 (standard library only), runs air-gapped, and never writes raw PII to logs or exports: identifiers are HMAC-SHA256 salted before processing.

## Verified state (2026-12-18)

- `python3 -m pytest -q` → **131 passed, 38 subtests passed**
- `python3 test_claim_fixtures.py` → all core fixtures and dark-pattern checks pass
- `./gradlew :app:compileDebugKotlin --offline` → **BUILD SUCCESSFUL**
- `./gradlew :app:assembleDebug --offline` → **BUILD SUCCESSFUL** (44 tasks)
- Debug APK: `app/build/outputs/apk/debug/app-debug.apk` (57,366,504 bytes)
  SHA-256 `80516cd0f241d8acec5d7c6dc401ae1ba3e90f66933fcaf230446fe3ab1ce664`

## Material 3 add-ons

All add-ons are implemented with built-in Compose/Material 3 components, compiled into the debug APK, and reachable from the **Add-ons** and **Research** tabs in the main scaffold (`AuditDestination.M3_ADDONS` → `KeystoneM3AddOnCatalog`, `AuditDestination.M3_RESEARCH_ADDONS` → `KeystoneM3AddOnCatalogExtra`). Add-ons 36–37 are also wired into the real claim workflow.

| # | Add-on | Main M3 component(s) | File |
|---|--------|----------------------|------|
| 1 | Comparative split-pane | `BoxWithConstraints`, `OutlinedCard` | `ui/m3/KeystoneM3AddOns1.kt` |
| 2 | Claim-dispute wizard | `LinearProgressIndicator`, cards, buttons | `ui/m3/KeystoneM3AddOns2.kt` |
| 3 | Evidence vault | `FilterChip`, clickable cards | `ui/m3/KeystoneM3AddOns3.kt` |
| 4 | PA law quick search | `OutlinedTextField`, `DropdownMenu` | `ui/m3/KeystoneM3AddOns4.kt` |
| 5 | Accessibility "Senior" mode | `Switch`, labelled `Surface` | `ui/m3/KeystoneM3AddOns5.kt` |
| 6 | Appeal letter generator | Text fields, `ExtendedFloatingActionButton` | `ui/m3/KeystoneM3AddOns6.kt` |
| 7 | Audit lifecycle timeline | `Icon`, `Text`, `HorizontalDivider` | `ui/m3/KeystoneM3AddOns7.kt` |
| 8 | Community hacks feed | `FilterChip`, `ElevatedCard` | `ui/m3/KeystoneM3AddOns8.kt` |
| 9 | Privacy dashboard | `ListItem`, `Switch`, `OutlinedCard` | `ui/m3/KeystoneM3AddOns9.kt` |
| 10 | Offline sync banner | `Surface`, `Icon`, `TextButton` | `ui/m3/KeystoneM3AddOns10.kt` |
| 11 | Dynamic audit-state theming | `MaterialTheme` color scheme, `AssistChip` | `ui/m3/KeystoneM3AddOns11.kt` |
| 12 | Segmented command bar | `SingleChoiceSegmentedButtonRow` | `ui/m3/KeystoneM3AddOns12.kt` |
| 13 | Bottom-sheet policy explorer | `ModalBottomSheet`, `OutlinedTextField` | `ui/m3/KeystoneM3AddOns13.kt` |
| 14 | Card progress bars | `Card`, `LinearProgressIndicator` | `ui/m3/KeystoneM3AddOns14.kt` |
| 15 | Navigation rail | `NavigationRail`, `NavigationRailItem` | `ui/m3/KeystoneM3AddOns15.kt` |
| 16 | Context-aware extended FAB | `ExtendedFloatingActionButton` | `ui/m3/KeystoneM3AddOns16.kt` |
| 17 | Research library drawer | `ModalNavigationDrawer`, `NavigationDrawerItem` | `ui/m3/KeystoneM3AddOns17.kt` |
| 18 | Research filter chips | `FilterChip`, `AssistChip` | `ui/m3/KeystoneM3AddOns18.kt` |
| 19 | Search bar with suggestions | `SearchBar`, `SearchBarDefaults.InputField` | `ui/m3/KeystoneM3AddOns19.kt` |
| 20 | Vertical stepper cards | `OutlinedCard`, `Icon`, `Button` | `ui/m3/KeystoneM3AddOns20.kt` |

### Research, deadlines, and accessibility add-ons (21–35)

Reachable from the **Research** tab (`AuditDestination.M3_RESEARCH_ADDONS → KeystoneM3AddOnCatalogExtra`).

| # | Add-on | Main M3 component(s) | File |
|---|--------|----------------------|------|
| 21 | Source and citation drawer | `ModalBottomSheet` | `ui/m3/KeystoneM3AddOns21.kt` |
| 22 | Policy change comparison | `DatePickerDialog`, cards | `ui/m3/KeystoneM3AddOns22.kt` |
| 23 | Plain-language reader | `Card`, `TextButton` | `ui/m3/KeystoneM3AddOns23.kt` |
| 24 | “What's changed?” alerts | `BadgedBox`, `Snackbar` | `ui/m3/KeystoneM3AddOns24.kt` |
| 25 | Guided coverage research | `SegmentedButton`, `RadioButton` | `ui/m3/KeystoneM3AddOns25.kt` |
| 26 | Appeal checklist | `Checkbox` with status labels | `ui/m3/KeystoneM3AddOns26.kt` |
| 27 | Plan comparison workspace | `BoxWithConstraints`, `FilterChip` | `ui/m3/KeystoneM3AddOns27.kt` |
| 28 | Insurer / plan-year filters | `ExposedDropdownMenuBox` | `ui/m3/KeystoneM3AddOns28.kt` |
| 29 | Plain-language glossary | `TooltipBox`, `RichTooltip` | `ui/m3/KeystoneM3AddOns29.kt` |
| 30 | Appeal deadline tracker | `BadgedBox`, `DatePickerDialog` | `ui/m3/KeystoneM3AddOns30.kt` |
| 31 | Document comparison tabs | `PrimaryTabRow`, `Tab` | `ui/m3/KeystoneM3AddOns31.kt` |
| 32 | Submit confirmation dialog | `BasicAlertDialog` | `ui/m3/KeystoneM3AddOns32.kt` |
| 33 | Accessibility settings | `Slider`, `Switch` | `ui/m3/KeystoneM3AddOns33.kt` |
| 34 | Undo delete snackbar | `Snackbar` with Undo | `ui/m3/KeystoneM3AddOns34.kt` |
| 35 | Adaptive home dashboard | `BoxWithConstraints`, clickable `Card` | `ui/m3/KeystoneM3AddOns35.kt` |
| 36 | Research results with source metadata | `ListItem`, `AssistChip` | `ui/m3/KeystoneM3AddOns36.kt` |
| 37 | Unverified citation dialog | `BasicAlertDialog` | `ui/m3/KeystoneM3AddOns37.kt` |

Shared UI models: `ui/m3/KeystoneM3AddOnModels.kt`. Catalog screens: `ui/m3/KeystoneM3AddOnCatalog.kt` and `ui/m3/KeystoneM3AddOnCatalogExtra.kt`. Carousel and PullToRefresh components were intentionally skipped because they are not in the cached Material 3 1.5.0 API.

**Design rule:** color is never the only signal. Every status has a written label and an icon, source dates are visible, and both the drawer and the segmented bar keep the user oriented. The add-on catalog uses sample text only — no real claim data.

## Claim workflow

The claim ledger starts empty. Its empty state offers an explicit **Load sample claims** action; the two records in `ui/audit/SampleClaims.kt` are labelled `SAMPLE-` and contain no member data. From a claim:

- Tapping a statute chip opens an honest citation dialog: no source date or full text is loaded locally, and the patient can route to the research library. Nothing is invented.
- **Prep Appeal** moves to the Research tab, where the appeal checklist, deadline tracker, and submit-confirmation dialog live.

There is no verified claim import source yet, so real claims cannot enter the ledger. Sample records must never be presented as patient data.

## Safety and legal notes

- This is not legal advice. Appeal deadlines depend on plan type and must be confirmed with an official source.
- Dark-pattern safeguards in the Python core: R010 zero-payment integrity, R011 outlier consensus (MAD + IQR + percentile, ≥2/3), R012 GFE $400 variance boundary, vague-denial blacklist, deterministic SHA-256 ingestion, HMAC-SHA256 PII sanitization, canonical-path self-exclusion, ReDoS-safe regexes.
- `.antigem/keystone_health/pii_salt.bin` and `fixtures.json` are local-only and must never be committed.

## Build and verify

```sh
# Python audit core
python3 -m pytest -q
python3 test_claim_fixtures.py

# Android (Gradle 8.9, JDK 21, Compose BOM 2025.12.00)
./gradlew :app:compileDebugKotlin --offline
./gradlew :app:assembleDebug --offline

# Manifest ledger
python3 scripts/manifest_tool.py write
LC_ALL=C sha256sum -c MANIFEST.sha256 --quiet
```

Full handover, repository inventory, and release notes: `HANDOVER.json`, `ROOT_README.md`, `RELEASE_NOTES_v1.0.0.md`, `RELEASE_NOTES_v1.0.1.md`.
