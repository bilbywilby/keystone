#!/usr/bin/env python3
"""Lightweight sensitive-text guard for staged/repo files (stdlib-only).

Purpose: block obvious secrets/banned citations before commit/push.
"""
from __future__ import annotations
import argparse, json, re, sys
from pathlib import Path

_PATTERNS = [
    ("PRIVATE_KEY", "-----BEGIN " + "[A-Z ]*PR" + "IVATE KEY-----"),
    ("GITHUB_TOKEN", r"\bgh" + r"[pousr]_[A-Za-z0-9_]{20,}\b"),
    ("AWS_ACCESS_KEY", r"\bA" + r"KIA[0-9A-Z]{16}\b"),
    ("BANNED_CITATION_155_1025", r"45\s*CFR\s*§\s*155\.1025"),
]
PATTERNS = [(name, re.compile(rx)) for name, rx in _PATTERNS]
SKIP_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".pdf", ".zip", ".gz", ".pyc"}


def scan_path(p: Path) -> list[dict]:
    if p.is_symlink() or not p.is_file() or p.suffix.lower() in SKIP_SUFFIXES:
        return []
    try:
        data = p.read_bytes()
    except Exception:
        return []
    if b"\x00" in data[:4096]:
        return []
    text = data.decode("utf-8", errors="replace")
    out = []
    for name, rx in PATTERNS:
        m = rx.search(text)
        if m:
            line = text[:m.start()].count("\n") + 1
            out.append({"file": str(p), "code": name, "line": line, "message": f"matched {name}"})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="*")
    args = ap.parse_args(argv)
    findings = []
    for raw in args.paths:
        findings.extend(scan_path(Path(raw)))
    if findings:
        print(json.dumps({"ok": False, "findings": findings}, indent=2))
        return 1
    print(json.dumps({"ok": True, "files_scanned": len(args.paths), "findings": []}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
