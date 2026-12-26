#!/usr/bin/env python3
"""Fail-closed local link check for docs/wiki markdown pages (no network)."""
from __future__ import annotations
import re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WIKI = ROOT / "docs" / "wiki"
LINK = re.compile(r"\[[^\]]+\]\(([^)#]+)\)")

def main(argv=None):
    if not WIKI.is_dir():
        print("MISSING docs/wiki"); return 2
    md = {p.stem for p in WIKI.glob("*.md")}
    findings = []
    for p in sorted(WIKI.glob("*.md")):
        for t in LINK.findall(p.read_text(encoding="utf-8", errors="replace")):
            t=t.strip()
            if not t or t.startswith(("http://","https://","mailto:","#")):
                continue
            target = t[:-3] if t.endswith('.md') else t
            if target not in md:
                findings.append({"file": p.name, "target": t})
    ok = len(findings) == 0
    print(__import__('json').dumps({"ok": ok, "files_checked": len(list(WIKI.glob('*.md'))), "broken": findings}, ensure_ascii=False, indent=2))
    return 0 if ok else 1

if __name__ == '__main__':
    raise SystemExit(main())
