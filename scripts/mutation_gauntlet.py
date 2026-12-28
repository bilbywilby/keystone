#!/usr/bin/env python3
"""Mutation gauntlet CLI (Item 4).

Apply deterministic mutations to golden claim fixtures, rerun the audit
engine, and compare each mutated verdict against the baseline.  Exit
non-zero (CI fail) when any verdict changes without a recorded reason in
the mutation-gauntlet reasons registry.

Use case:
  python3 scripts/mutation_gauntlet.py \
      Health/fixtures/claim_fixtures_multiline.json \
      Health/resources/mutation_gauntlet_mutations.json \
      Health/resources/mutation_gauntlet_reasons.json \
      --format json --out /tmp/gauntlet_report.json

Exit codes:
  0 = all verdicts stable or changes have recorded reasons
  1 = one or more verdict changes lack a recorded reason (CI fail)
  2 = usage/input error
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Health"))
sys.path.insert(0, str(ROOT / "Health" / "src"))

from src.audit_engine import AuditEngine, INITIAL_RULE_BENCHMARK  # noqa: E402
from src.gpci_coverage import CoverageMap  # noqa: E402
from src.mutation_gauntlet import gauntlet_from_files  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="Mutation gauntlet: verdict stability under deterministic claim mutations."
    )
    ap.add_argument("claim_file", help="Golden claim JSON fixture (array or single object)")
    ap.add_argument("mutations_file", help="Mutation definitions JSON")
    ap.add_argument(
        "reasons_file",
        nargs="?",
        default=None,
        help="Reasons registry JSON (mutation_id -> reason). Optional; defaults to empty.",
    )
    ap.add_argument(
        "--format",
        choices=["json", "markdown"],
        default="markdown",
        help="Output format (default: markdown)",
    )
    ap.add_argument(
        "--out",
        default=None,
        help="Write report to this file instead of stdout",
    )
    ap.add_argument(
        "--pack-dir",
        default=None,
        help="Optional verified MPFS/GPCI/NCCI pack dir for coverage-aware auditing",
    )
    return ap


def main(argv=None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)

    claim_file = Path(args.claim_file)
    mutations_file = Path(args.mutations_file)
    reasons_file = Path(args.reasons_file) if args.reasons_file else None

    if not claim_file.is_file():
        print(json.dumps({"ok": False, "error": f"claim file not found: {claim_file}"}))
        return 2
    if not mutations_file.is_file():
        print(json.dumps({"ok": False, "error": f"mutations file not found: {mutations_file}"}))
        return 2

    coverage_map = None
    if args.pack_dir:
        pack_dir = Path(args.pack_dir)
        if pack_dir.is_dir():
            coverage_map = CoverageMap.from_pack_dir(pack_dir)

    engine = AuditEngine(INITIAL_RULE_BENCHMARK, coverage_map=coverage_map)

    try:
        report = gauntlet_from_files(
            [claim_file],
            mutations_file,
            reasons_file or Path("/dev/null"),
            engine=engine,
            coverage_map=coverage_map,
        )
    except (json.JSONDecodeError, ValueError, OSError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 2

    report_text = report.to_json() if args.format == "json" else report.to_markdown()

    if args.out:
        Path(args.out).write_text(report_text, encoding="utf-8")
        print(json.dumps({"ok": True, "ci_pass": report.ci_pass, "written": str(args.out)}))
    else:
        print(report_text)
    return 0 if report.ci_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
