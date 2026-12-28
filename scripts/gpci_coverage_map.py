#!/usr/bin/env python3
"""Public GPCI/MPFS coverage map CLI (Item 3).

Emits a machine-readable (JSON) or human-readable (markdown) coverage map
showing which rating areas and (rating_area, hcpcs_code) pairs the engine
can assess, and which it refuses to guess.  Built from the verified
MPFS/GPCI/NCCI pack data only — no guessing, no fabrication.

Use case:
  python3 scripts/gpci_coverage_map.py Health/fixtures/packs_mpfs/current
  python3 scripts/gpci_coverage_map.py Health/fixtures/packs_mpfs/current --format json --out /tmp/coverage.json

Exit codes:
  0 = success
  1 = error (missing pack dir, etc.)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Health"))
sys.path.insert(0, str(ROOT / "Health" / "src"))

from src.gpci_coverage import CoverageMap, UnverifiedGpciError  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="Public GPCI/MPFS coverage map: assessable vs refused rating areas/codes."
    )
    ap.add_argument(
        "pack_dir",
        help="Verified MPFS/GPCI/NCCI pack directory (contains gpci.jsonl, mpfs.jsonl, ncci_ptp.jsonl)",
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
        "--check",
        nargs=2,
        metavar=("RATING_AREA", "HCPCS_CODE"),
        help="Check whether a single (rating_area, code) pair is assessable",
    )
    return ap


def main(argv=None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)

    pack_dir = Path(args.pack_dir)
    if not pack_dir.is_dir():
        print(json.dumps({"ok": False, "error": f"pack directory not found: {pack_dir}"}))
        return 1

    try:
        cmap = CoverageMap.from_pack_dir(pack_dir)
    except (ValueError, OSError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 1

    if args.check:
        ra, code = args.check
        try:
            entry = cmap.require_code(ra, code)
            result = {
                "ok": True,
                "rating_area": ra,
                "hcpcs_code": code,
                "assessable": True,
                "reason": entry.reason,
                "gpci": entry.gpci,
                "mpfs": entry.mpfs,
            }
        except UnverifiedGpciError as exc:
            result = {
                "ok": True,
                "rating_area": ra,
                "hcpcs_code": code,
                "assessable": False,
                "reason": exc.reason,
                "error": exc.to_dict(),
            }
        report = json.dumps(result, indent=2, ensure_ascii=False)
    else:
        report = (
            cmap.coverage_report()
            if args.format == "json"
            else cmap.to_markdown()
        )
        if args.format == "json":
            report = json.dumps(report, indent=2, ensure_ascii=False)

    if args.out:
        Path(args.out).write_text(report, encoding="utf-8")
        print(json.dumps({"ok": True, "written": str(args.out)}))
    else:
        print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
