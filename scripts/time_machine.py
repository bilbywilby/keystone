#!/usr/bin/env python3
"""Time-machine CLI: audit a claim under historical rules, then diff vs today.

Purpose:
  Run the forensic audit engine twice on the same claim — once under the
  rule/rate revision in force on its service date (historical), once under
  the current revision — and report what would differ today.  This defeats
  temporal/versioning blindness: historical claims are judged by the rules
  that actually applied, and the delta is made explicit.

  Stdlib-only, no network, no PII.  Receipts carry input_hash, rule_version,
  rate_table_hash and commit so anyone can rerun and get a byte-identical
  result (see Item 1 audit receipt).

Use case:
  python3 scripts/time_machine.py Health/fixtures/claim_fixtures.json \
      --versions-dir Health/benchmarks/versions \
      --as-of 2022-06-15 \
      --format json   # json | markdown (default: markdown)

Exit codes:
  0 = success
  1 = error (missing file, bad JSON, etc.)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Health"))
sys.path.insert(0, str(ROOT / "Health" / "src"))

from src.schema import ClaimRecord  # noqa: E402
from src.time_machine import (  # noqa: E402
    TimeMachineResult,
    audit_claim_historical,
)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Time-machine audit: historical vs current rules.")
    ap.add_argument("claim", help="Path to a claim JSON file")
    ap.add_argument(
        "--versions-dir",
        default=str(ROOT / "Health" / "benchmarks" / "versions"),
        help="Directory of versioned benchmark JSON files",
    )
    ap.add_argument(
        "--current-benchmark",
        default=None,
        help="Optional explicit current benchmark JSON (defaults to built-in current)",
    )
    ap.add_argument(
        "--format",
        choices=["json", "markdown"],
        default="markdown",
        help="Output format (default: markdown)",
    )
    ap.add_argument(
        "--output",
        default=None,
        help="Write report to this file instead of stdout",
    )
    return ap


def main(argv=None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)

    claim_path = Path(args.claim)
    if not claim_path.is_file():
        print(json.dumps({"ok": False, "error": f"claim file not found: {claim_path}"}))
        return 1

    versions_dir = Path(args.versions_dir)
    if not versions_dir.is_dir():
        print(
            json.dumps(
                {"ok": False, "error": f"versions directory not found: {versions_dir}"}
            )
        )
        return 1

    current_benchmark_path = None
    if args.current_benchmark:
        current_benchmark_path = Path(args.current_benchmark)
        if not current_benchmark_path.is_file():
            print(
                json.dumps(
                    {
                        "ok": False,
                        "error": f"current benchmark not found: {current_benchmark_path}",
                    }
                )
            )
            return 1

    try:
        result: TimeMachineResult = audit_claim_historical(
            claim_path,
            versions_dir,
            current_benchmark_path=current_benchmark_path,
        )
    except (json.JSONDecodeError, ValueError, OSError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 1

    report = result.to_json() if args.format == "json" else result.to_markdown()

    if args.output:
        Path(args.output).write_text(report, encoding="utf-8")
        print(json.dumps({"ok": True, "written": str(args.output), "changed": result.changed}))
    else:
        print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
