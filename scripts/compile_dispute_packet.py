#!/usr/bin/env python3
"""Compile a deterministic dispute/appeal packet (KH packet compiler CLI)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from wildcards.packet_compiler import compile_packet  # noqa: E402


def _load_json(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Compile deterministic dispute packet")
    p.add_argument("--out", required=True, help="Output directory")
    p.add_argument("--case-id", required=True)
    p.add_argument("--summary-json", required=True, help="JSON file with summary object")
    p.add_argument("--findings-json", help="JSON file with findings list")
    p.add_argument("--exhibits-json", help="JSON file with exhibits list")
    p.add_argument("--citations-json", help="JSON file with citations list")
    p.add_argument("--generated-at", default=None, help="Deterministic timestamp (optional)")
    args = p.parse_args(argv)

    summary = _load_json(args.summary_json)
    findings = _load_json(args.findings_json) if args.findings_json else []
    exhibits = _load_json(args.exhibits_json) if args.exhibits_json else []
    citations = _load_json(args.citations_json) if args.citations_json else []
    for name, val, typ in [("summary", summary, dict), ("findings", findings, list), ("exhibits", exhibits, list), ("citations", citations, list)]:
        if not isinstance(val, typ):
            print(json.dumps({"ok": False, "error": f"{name} must be {typ.__name__}"}), file=sys.stderr)
            return 2
    manifest = compile_packet(Path(args.out), case_id=args.case_id, summary=summary, findings=findings, exhibits=exhibits, citations=citations, generated_at=args.generated_at)
    print(json.dumps({"ok": True, "out": args.out, "manifest_entries": len(manifest)}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
