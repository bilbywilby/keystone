#!/usr/bin/env python3
"""Record dispute outcomes (aggregate-friendly, no PHI) (stdlib-only)."""
from __future__ import annotations
import argparse, json
from pathlib import Path

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('--log', required=True)
    ap.add_argument('--case-id', required=True)
    ap.add_argument('--outcome', choices=['reduced','overturned','denied','ignored','other'], required=True)
    ap.add_argument('--note', default='')
    args=ap.parse_args(argv)
    p=Path(args.log); p.parent.mkdir(parents=True, exist_ok=True)
    rec={'case_id':args.case_id,'outcome':args.outcome,'note':args.note}
    with p.open('a', encoding='utf-8') as f: f.write(json.dumps(rec, ensure_ascii=False)+'\n')
    print(json.dumps({'ok':True,'log':str(p),'recorded':rec}, ensure_ascii=False))
    return 0
if __name__=='__main__': raise SystemExit(main())
