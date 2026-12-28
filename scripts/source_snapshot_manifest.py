#!/usr/bin/env python3
"""Record SHA-256 hashes of source files used in a run (stdlib-only)."""
from __future__ import annotations
import argparse, hashlib, json
from pathlib import Path

def sha256(p:Path):
    h=hashlib.sha256();
    with p.open('rb') as f:
        for c in iter(lambda:f.read(1024*1024), b''): h.update(c)
    return h.hexdigest()

def main(argv=None):
    ap=argparse.ArgumentParser(); ap.add_argument('--file', action='append', default=[]); ap.add_argument('--out', required=True)
    args=ap.parse_args(argv)
    entries=[]
    for raw in args.file:
        p=Path(raw)
        if not p.exists() or not p.is_file():
            entries.append({'path':raw,'missing':True})
        else:
            entries.append({'path':raw,'sha256':sha256(p),'bytes':p.stat().st_size})
    report={'ok':all(not e.get('missing') for e in entries),'count':len(entries),'files':entries}
    Path(args.out).write_text(json.dumps(report, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
    print(json.dumps({'ok':report['ok'],'count':len(entries)}, ensure_ascii=False)); return 0 if report['ok'] else 1
if __name__=='__main__': raise SystemExit(main())
