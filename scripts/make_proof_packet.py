#!/usr/bin/env python3
"""Create a proof-carrying packet summary (hashes + artifacts) (stdlib-only)."""
from __future__ import annotations
import argparse, hashlib, json
from pathlib import Path

def h(p: Path): b=p.read_bytes(); return {'path':str(p), 'sha256':hashlib.sha256(b).hexdigest(), 'bytes':len(b)}

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('--file', action='append', default=[], help='label=path')
    ap.add_argument('--out', required=True)
    args=ap.parse_args(argv)
    items=[]
    for spec in args.file:
        if '=' not in spec: continue
        label, path = spec.split('=',1)
        p=Path(path)
        if p.exists() and p.is_file():
            rec=h(p); rec['label']=label; items.append(rec)
    obj={'schema_version':'1.0.0','kind':'proof_packet','files':items,'note':'Verify by recomputing sha256 over listed files. No network required.'}
    Path(args.out).write_text(json.dumps(obj, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(json.dumps({'ok':True,'out':args.out,'files':len(items)}, ensure_ascii=False))
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
