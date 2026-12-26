#!/usr/bin/env python3
"""Append a hash-chained call log entry (stdlib-only, local)."""
from __future__ import annotations
import argparse, hashlib, json
from pathlib import Path
from datetime import datetime, timezone

def sha(s): return hashlib.sha256(s.encode('utf-8')).hexdigest()

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('--log', required=True)
    ap.add_argument('--date', required=True)
    ap.add_argument('--who', required=True, help='Representative/office (no PHI needed)')
    ap.add_argument('--ref', default='')
    ap.add_argument('--promise', default='')
    ap.add_argument('--notes', default='')
    args=ap.parse_args(argv)
    p=Path(args.log)
    prev='0'*64
    if p.exists():
        for line in p.read_text(encoding='utf-8').splitlines():
            line=line.strip()
            if not line: continue
            try: obj=json.loads(line); prev=obj.get('entry_hash',prev)
            except Exception: pass
    entry={'ts':datetime.now(timezone.utc).isoformat(),'date':args.date,'who':args.who,'reference_number':args.ref,'promise':args.promise,'notes':args.notes,'prev_hash':prev}
    entry['entry_hash']=sha(json.dumps(entry, sort_keys=True, ensure_ascii=False))
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('a', encoding='utf-8') as f: f.write(json.dumps(entry, ensure_ascii=False)+'\n')
    print(json.dumps({'ok':True,'log':str(p),'entry_hash':entry['entry_hash'],'prev_hash':prev}, ensure_ascii=False))
    return 0
if __name__=='__main__': raise SystemExit(main())
