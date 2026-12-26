#!/usr/bin/env python3
"""Scaffold: chunk a case summary into offline QR handoff frames (stdlib-only, no QR rendering)."""
from __future__ import annotations
import argparse, json, hashlib, base64
from pathlib import Path
def main(argv=None):
    ap=argparse.ArgumentParser(); ap.add_argument('--input',required=True); ap.add_argument('--out',required=True); ap.add_argument('--chunk-size',type=int,default=800); args=ap.parse_args(argv)
    b=Path(args.input).read_bytes()
    digest=hashlib.sha256(b).hexdigest()
    payload=base64.b64encode(b).decode('ascii')
    chunks=[payload[i:i+args.chunk_size] for i in range(0,len(payload),args.chunk_size)] or ['']
    frames=[{'kind':'keystone_qr_frame','v':1,'sha256':digest,'i':i+1,'n':len(chunks),'data':c} for i,c in enumerate(chunks)]
    Path(args.out).write_text(json.dumps({'frames':frames,'note':'Render frames as QR with an external QR tool; verify sha256 after reassembly. No server.'},ensure_ascii=False, indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'ok':True,'out':args.out,'frames':len(frames),'sha256':digest},ensure_ascii=False)); return 0
if __name__=='__main__': raise SystemExit(main())
