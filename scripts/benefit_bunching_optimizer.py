#!/usr/bin/env python3
"""Benefit-bunching optimizer scaffold (stdlib-only)."""
from __future__ import annotations
import argparse, json
from pathlib import Path

def main(argv=None):
    ap=argparse.ArgumentParser(); ap.add_argument('--input', required=True); ap.add_argument('--annual-deductible', type=float, default=0); ap.add_argument('--out', required=True)
    args=ap.parse_args(argv)
    rows=json.loads(Path(args.input).read_text())
    by_year={}
    for r in rows:
        y=str(r.get('service_date',''))[:4] or 'unknown'
        by_year.setdefault(y,0.0)
        by_year[y]+=float(r.get('allowed_amount') or 0)
    recs=[]
    for y,total in sorted(by_year.items()):
        if args.annual_deductible and total>args.annual_deductible:
            recs.append({'year':y,'total_allowed':round(total,2),'note':'May exceed deductible in same year; review timing/accumulator (informational).'})
    Path(args.out).write_text(json.dumps({'ok':True,'by_year':{k:round(v,2) for k,v in by_year.items()},'recommendations':recs}, indent=2, ensure_ascii=False)+"\n", encoding='utf-8')
    print(json.dumps({'ok':True,'years':len(by_year)}, ensure_ascii=False)); return 0
if __name__=='__main__': raise SystemExit(main())
