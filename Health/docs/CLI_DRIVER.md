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
