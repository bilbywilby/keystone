#!/usr/bin/env python3
"""Preview likely identifiers before export (stdlib-only, local)."""
from __future__ import annotations
import argparse, json, re
from pathlib import Path

PATTERNS = {
    'SSN_LIKE': re.compile(r'\b\d{3}-\d{2}-\d{4}\b'),
    'DOB_LIKE': re.compile(r'\b(?:DOB|Date of Birth)[:\s]+\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b', re.I),
    'EMAIL': re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b'),
    'PHONE': re.compile(r'\b(?:\+1[-. ]?)?\(?\d{3}\)?[-. ]\d{3}[-. ]\d{4}\b'),
    'LONG_NUMBER': re.compile(r'\b\d{10,}\b'),
}

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('--file', required=True)
    args=ap.parse_args(argv)
    text=Path(args.file).read_text(encoding='utf-8', errors='replace')
    hits=[]
    for name, rx in PATTERNS.items():
        for m in rx.finditer(text):
            s=m.group(0)
            masked = s[:2] + '*'*(max(0,len(s)-4)) + s[-2:] if len(s)>4 else '***'
            hits.append({'type':name,'masked':masked,'index':m.start()})
    print(json.dumps({'ok':True,'file':args.file,'hits':hits,'count':len(hits),'note':'Review before sharing. Local scan only.'}, ensure_ascii=False, indent=2))
    return 0
if __name__=='__main__': raise SystemExit(main())
