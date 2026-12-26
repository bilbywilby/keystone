<!--
==============================================================================
Health/docs/cli_driver.md
CLI Driver & Appeal-Packet Contract (human-readable spec)
------------------------------------------------------------------------------
Purpose:
  Documents the `python -m src.cli_driver` interface, including the
  `appeal-packet` subcommand, supported flags, and output/exit contracts.

Key contracts:
  - Positional claim input (file or directory) accepted.
  - `--benchmark <path>` optional benchmark input.
  - `--format json` is NOT supported (rejected) for the base command.
  - `appeal-packet` emits JSON receipt to stdout; validation summaries/errors go
    to stderr (use `--error-summary` for grouped stderr summary).
  - Deterministic packet rendering when fixed `--generated-utc`/`--packet-id` used.

Run (examples):
  cd Health
  python3 -m src.cli_driver --help
  python3 -m src.cli_driver appeal-packet fixtures/claim_fixtures.json -o /tmp/out.md --error-summary

Verification:
  python3 -m unittest Health.tests.test_cli_driver_contract -v
  python3 -m unittest Health.tests.test_claim_fixtures_cli_determinism -v
==============================================================================
-->

Health/src/cli_driver.py accepts a positional <claim_json_path|directory_path> and an optional --benchmark <bench_json_path>, emitting a Markdown report to stdout. It does not implement a --format flag, and the fixture corpus uses EXP-2023-001, NSA-2023-017, and 501R-2023-042.

# Keystone Health CLI Driver Specification

## Synopsis

```bash
python -m src.cli_driver <claim_json_path|directory_path> [--benchmark <bench_json_path>]
```

Arguments
 * <claim_json_path|directory_path> (required positional): Path to a single claim JSON file or a directory of claim fixtures.
 * --benchmark <bench_json_path> (optional): Path to a benchmark JSON file used for valuation/outlier comparisons.

Output Contract
 * Emits Markdown to stdout (no --format flag is supported).
 * Deterministic serialization with integer minor units (*_cents) and HMAC-SHA256 sanitized identifiers.

Fixture IDs (Health/fixtures/claim_fixtures.json)
 * EXP-2023-001 — Pennsylvania Statute of Limitations (SOL) scenario.
 * NSA-2023-017 — No Surprises Act out-of-network (OON) scenario.
 * 501R-2023-042 — Section 501(r) ECA scenario.


## Related: Fixture Manifest Tool (read-only CI gate)

`Health/src/fixtures_manifest_tool.py` (stdlib-only) maintains/verifies `Health/fixtures/fixtures_manifest.json`.

- `populate` — recomputes `sha256_raw_utf8`/`byte_length` (atomic write). `--sync-orphans` scaffolds missing on-disk fixtures; default refuses orphans. `--json` emits a JSON receipt to stdout (`{"ok":true,"entries":N,"manifest":"..."}`).
- `verify` — enforces digest/byte/record-count/parser/symlink/orphan rules. `--json` emits JSON receipt to stdout; grouped summary to stderr; `--summary-file` (atomic) optional. `--schema` optional cross-check.

CI rule: never run `populate` or `--sync-orphans` in CI. Run `verify --json` and `MANIFEST.sha256` checks (see `scripts/verify_manifest_gate.sh` / `.github/workflows/fixtures_manifest_gate.yml`).
