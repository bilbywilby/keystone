#!/usr/bin/env python3
"""Lint a generated letter for placeholders/promise language/basic citation issues (stdlib-only)."""
from __future__ import annotations
import argparse, json, re
from pathlib import Path

PROMISES = [r'\bguarantee\b', r'\bwill (?:definitely|certainly) win\b', r'\bpromise\b', r'\b100% (?:success|guaranteed)\b']
PLACEHOLDERS = [r'\[INSERT[^\]]*\]', r'\bTODO\b', r'<FILL', r'\{\{[^}]+\}\}']

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('--file', required=True)
    args=ap.parse_args(argv)
    text=Path(args.file).read_text(encoding='utf-8', errors='replace')
    findings=[]
    for pat in PLACEHOLDERS:
        for m in re.finditer(pat, text, re.IGNORECASE):
            findings.append({'code':'PLACEHOLDER_LEFT','match':m.group(0)[:80]})
    for pat in PROMISES:
        for m in re.finditer(pat, text, re.IGNORECASE):
            findings.append({'code':'PROMISE_LANGUAGE','match':m.group(0)[:80]})
    # citation sanity: flag obviously expired year markers like 2020-01-01 in "effective" context? keep light
    for m in re.finditer(r'effective\s+(20\d{2}-\d{2}-\d{2})', text, re.IGNORECASE):
        findings.append({'code':'EFFECTIVE_DATE_PRESENT_REVIEW','date':m.group(1)})
    ok = not any(f['code'] in ('PLACEHOLDER_LEFT','PROMISE_LANGUAGE') for f in findings)
    print(json.dumps({'ok':ok,'file':args.file,'findings':findings}, ensure_ascii=False, indent=2))
    return 0 if ok else 1
if __name__=='__main__': raise SystemExit(main())
