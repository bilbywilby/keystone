#!/usr/bin/env python3
"""Write a deterministic attestation JSON for a packet directory (stdlib-only)."""
from __future__ import annotations
import argparse, hashlib, json
from pathlib import Path

def sha256(p:Path):
    h=hashlib.sha256();
    with p.open('rb') as f:
        for c in iter(lambda:f.read(1024*1024), b''): h.update(c)
    return h.hexdigest()

def main(argv=None):
    ap=argparse.ArgumentParser(); ap.add_argument('--packet-dir', required=True); ap.add_argument('--out', required=True); ap.add_argument('--as-of', default='')
    args=ap.parse_args(argv)
    d=Path(args.packet_dir)
    files=[]
    for p in sorted(x for x in d.rglob('*') if x.is_file()):
        files.append({'path':str(p.relative_to(d)),'sha256':sha256(p),'bytes':p.stat().st_size})
    root = hashlib.sha256(json.dumps(files, sort_keys=True, separators=(',',':')).encode()).hexdigest()
    report={'ok':True,'as_of':args.as_of or None,'packet_dir':str(d),'file_count':len(files),'root_sha256':root,'files':files}
    Path(args.out).write_text(json.dumps(report, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
    print(json.dumps({'ok':True,'file_count':len(files),'root_sha256':root}, ensure_ascii=False)); return 0
if __name__=='__main__': raise SystemExit(main())
