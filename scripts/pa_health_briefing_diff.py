#!/usr/bin/env python3
"""Diff two PA health briefing markdown or snapshot JSON files (stdlib-only).

Purpose:
  Produce a compact, reviewable changelog between dated briefing artifacts.
Use case:
  python3 scripts/pa_health_briefing_diff.py briefings/pa-health-public/2026-12-01.md briefings/pa-health-public/2026-12-26.md
  python3 scripts/pa_health_briefing_diff.py old.snapshot.json new.snapshot.json --json
"""

from __future__ import annotations

import argparse
import difflib
import json
from pathlib import Path


def _read_text(path: Path) -> str:
    if path.is_symlink():
        raise ValueError(f"refusing symlink: {path}")
    return path.read_text(encoding="utf-8")


def _normalize_snapshot(text: str) -> str:
    obj = json.loads(text)
    return json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("--json", action="store_true", help="Emit machine-readable diff summary")
    ap.add_argument("--context", type=int, default=3)
    args = ap.parse_args(argv)

    old_p, new_p = Path(args.old), Path(args.new)
    try:
        old_t = _read_text(old_p)
        new_t = _read_text(new_p)
        if old_p.suffix == ".json" or new_p.suffix == ".json":
            old_t = _normalize_snapshot(old_t)
            new_t = _normalize_snapshot(new_t)
    except Exception as e:
        msg = str(e)
        if args.json:
            print(json.dumps({"ok": False, "error": msg}, indent=2))
        else:
            print(f"ERROR: {msg}")
        return 2

    old_lines = old_t.splitlines(keepends=True)
    new_lines = new_t.splitlines(keepends=True)
    diff = list(difflib.unified_diff(old_lines, new_lines, fromfile=str(old_p), tofile=str(new_p), n=args.context))
    added = sum(1 for l in diff if l.startswith('+') and not l.startswith('+++'))
    removed = sum(1 for l in diff if l.startswith('-') and not l.startswith('---'))
    summary = {
        "ok": True,
        "old": str(old_p),
        "new": str(new_p),
        "changed": bool(diff),
        "added_lines": added,
        "removed_lines": removed,
    }
    if args.json:
        summary["diff"] = "".join(diff)
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    else:
        print(f"old: {old_p}")
        print(f"new: {new_p}")
        print(f"changed: {summary['changed']} (+{added}/-{removed})")
        if diff:
            print("---")
            sys.stdout.write("".join(diff))
    return 0


if __name__ == "__main__":
    import sys
    raise SystemExit(main())
