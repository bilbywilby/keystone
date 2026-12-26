# Keystone Health — File Guide (What each file is for)

<!--
Purpose: Quick map of important files/paths so a user (or maintainer) can find the right tool fast.
Rule: This is a guide, not a contract. If behavior differs, the script/test source is authoritative.
-->

## Start here (Peepaw/Meemaw)
| Path | Purpose | When to use |
|---|---|---|
| `START_HERE.md` | Simplest entry point | First time using the repo |
| `EXPLAINED_FOR_FAMILY.md` | Plain-language explanation | Need non-technical overview |
| `docs/USE_CASES.md` | Step-by-step real-world examples | “Show me exactly what to run” |
| `scripts/peepaw_meemaw_check.sh` | One-command safe check | “Just check it works / check my file” |
| `scripts/check_my_file.sh` | Validate + plain-English summary for one file | You have one JSON file |
| `scripts/make_report.sh` | Make printable Markdown report | Need something to print/share |
| `scripts/make_case_folder.sh` | Create organized case folder | Starting a real-world case (use de-identified data) |
| `app/index.html` | Offline browser app (no internet) | Prefer clicking over terminal |
| `scripts/open_app.sh` | Opens local app | Convenience launcher |

## Real-world resources (reference)
| Path | Purpose |
|---|---|
| `Health/resources/denial_playbook.md` | What common denials mean + next steps |
| `Health/resources/appeal_timeline_reference.json` | Appeal timeline reference data |
| `Health/resources/insurance_call_log_template.json` | Call log template (who/when/ref #) |
| `Health/resources/financial_assistance_501r_checklist.md` | 501(r) financial assistance checklist |
| `Health/resources/sample_case_walkthrough.md` | Sample case walkthrough |
| `Health/resources/dispute_letter_template.md` | Dispute letter template (review before use) |

## Core engine (maintainers)
| Path | Purpose |
|---|---|
| `Health/src/` | Core audit/validation/report code (stdlib-only) |
| `Health/src/cli_driver.py` | CLI entry for packet/engine workflows |
| `Health/src/plain_english_summary.py` | Plain-English summary (audit-output + raw claim shapes) |
| `Health/src/make_plain_report.py` | Markdown report generator |
| `Health/src/validate_audit_json.py` | Structural validator for audit-output JSON |
| `Health/src/fixtures_manifest_tool.py` | Fixture manifest populate/verify (integrity) |
| `Health/src/validation_summary.py` | Validation summary (stderr human-readable, stdout JSON-safe) |

## Fixtures / data (test + examples)
| Path | Purpose |
|---|---|
| `Health/fixtures/` | JSON fixtures (audit outputs and raw input where noted) |
| `Health/fixtures/fixtures_manifest.json` | SHA-256/byte-length/record-count ledger for fixtures |
| `Health/fixtures/packs_mpfs/prev|current/` | Synthetic MPFS/GPCI/NCCI pack fixtures for pack-diff gate |

## Verification / gates (run before push)
| Path | Purpose | Typical command |
|---|---|---|
| `scripts/run_all_checks.sh` | Full local gate | `PYTHONDONTWRITEBYTECODE=1 sh scripts/run_all_checks.sh` |
| `scripts/verify_manifest_gate.sh` | Manifest gate | `sh scripts/verify_manifest_gate.sh` |
| `scripts/validate_all_fixtures.sh` | Validate fixture JSONs (`OK` / `OK(raw)`) | `sh scripts/validate_all_fixtures.sh` |
| `scripts/run_manifest_negative_tests.sh` | Manifest negative CLI tests | `./scripts/run_manifest_negative_tests.sh` |
| `test_manifest_and_leak_guard.py` | Repo integrity/leak/manifest guard | `python3 -m unittest test_manifest_and_leak_guard -v` |

## Pack diff verifiers (advanced)
| Path | Purpose |
|---|---|
| `scripts/verify_pack_diff.py` | Generic JSON pack diff (MANIFEST.sha256 per pack, Decimal-only) |
| `scripts/verify_mpfs_gpci_ncci_pack_diff.py` | MPFS/GPCI/NCCI PTP pack diff (`pack.manifest.json` + jsonl tables) |
| `Health/tests/test_pack_diff_verifier.py` | Tests for generic pack diff verifier |
| `Health/tests/test_mpfs_gpci_ncci_pack_diff.py` | Tests for MPFS/GPCI/NCCI pack diff verifier |

## Docs / wiki
| Path | Purpose |
|---|---|
| `docs/wiki/` | Wiki source pages (versioned in repo) |
| `scripts/sync_wiki.sh` | Validate/sync wiki content |
| `PROJECT_GUIDE.md` | Full project guide |
| `Health/CHANGELOG.md` | Change history |

## Safety rules (all files)
- No PHI in samples/issues. No network calls.
- Money is integer cents (`*_cents`), never floats.
- JSON fixtures/resources: strict JSON (no BOM/duplicate keys/comments).
- Treat `FAIL`/exit 2 as “stop and fix input/integrity”, not as a claim decision.
