#!/usr/bin/env python3
"""Compare billed charge to local hospital price-transparency JSON (stdlib-only)."""
from __future__ import annotations
import argparse, json
from pathlib import Path
def main(argv=None):
    ap=argparse.ArgumentParser(); ap.add_argument('--price-file',required=True); ap.add_argument('--code',required=True); ap.add_argument('--billed-cents',type=int,required=True); args=ap.parse_args(argv)
    obj=json.loads(Path(args.price_file).read_text(encoding='utf-8'))
    items=obj.get('items') if isinstance(obj,dict) else obj
    match=None
    for it in (items or []):
        if isinstance(it,dict) and str(it.get('code'))==str(args.code):
            match=it; break
    if not match:
        print(json.dumps({'ok':True,'status':'NOT_FOUND','code':args.code},ensure_ascii=False)); return 0
    listed=match.get('price_cents')
    delta=None
    if isinstance(listed,int): delta=args.billed_cents-listed
    print(json.dumps({'ok':True,'status':'FOUND','code':args.code,'billed_cents':args.billed_cents,'listed_cents':listed,'delta_cents':delta,'note':'Use as dispute lead; confirm code/setting/date.'},ensure_ascii=False, indent=2))
    return 0
if __name__=='__main__': raise SystemExit(main())
