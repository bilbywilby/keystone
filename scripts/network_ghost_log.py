#!/usr/bin/env python3
"""Log 'ghost network' provider evidence (stdlib-only, no PHI)."""
from __future__ import annotations
import argparse, json
from pathlib import Path
def main(argv=None):
    ap=argparse.ArgumentParser(); ap.add_argument('--log',required=True); ap.add_argument('--provider',required=True); ap.add_argument('--listed-as',default='in-network'); ap.add_argument('--issue',required=True); ap.add_argument('--evidence',default=''); ap.add_argument('--date',required=True); args=ap.parse_args(argv)
    rec={'date':args.date,'provider':args.provider,'listed_as':args.listed_as,'issue':args.issue,'evidence':args.evidence}
    p=Path(args.log); p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('a',encoding='utf-8') as f: f.write(json.dumps(rec,ensure_ascii=False)+'\n')
    print(json.dumps({'ok':True,'log':str(p),'recorded':rec},ensure_ascii=False)); return 0
if __name__=='__main__': raise SystemExit(main())
