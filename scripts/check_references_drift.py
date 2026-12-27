#!/usr/bin/env python3
"""Fail-closed drift check: cited REF IDs must exist in REFERENCES.csv (stdlib-only)."""
from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path

REF_RE = re.compile(r"\[REF:([A-Z0-9._-]+)\]")


def load_ref_ids(path: Path) -> set[str]:
    ids: set[str] = set()
    with path.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            rid = (row.get("ref_id") or "").strip().upper()
            if rid:
                ids.add(rid)
    return ids


def scan_file(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8", errors="replace")
    return [m.group(1).upper() for m in REF_RE.finditer(text)]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--references", required=True)
    ap.add_argument("--scan", action="append", default=[], help="File or directory to scan (repeatable)")
    args = ap.parse_args(argv)

    refs = load_ref_ids(Path(args.references))
    errors = []
    cited = []
    for raw in args.scan:
        p = Path(raw)
        files = [p] if p.is_file() else [x for x in sorted(p.rglob("*")) if x.is_file() and x.suffix.lower() in {".md", ".txt", ".json", ".csv", ".html", ".py"}]
        for f in files:
            for ref in scan_file(f):
                cited.append({"file": str(f), "ref": ref})
                norm = ref if ref.startswith("REF-") else f"REF-{ref}"
                if norm not in refs and ref not in refs:
                    errors.append({"file": str(f), "ref": ref, "error": "UNKNOWN_REFERENCE_ID"})
    print(json.dumps({"ok": not errors, "references": args.references, "scanned_targets": args.scan, "cited_count": len(cited), "errors": errors}, indent=2, ensure_ascii=False))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
