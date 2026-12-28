#!/usr/bin/env python3
"""Deterministic deadline countdown report (stdlib-only)."""
from __future__ import annotations
import argparse, json
from datetime import date
from pathlib import Path

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('--input', required=True, help='JSON: {deadlines:[{label,due_date,...}]} or list')
    ap.add_argument('--as-of', required=True, help='YYYY-MM-DD (fixed for reproducibility)')
    ap.add_argument('--out', required=True)
    args=ap.parse_args(argv)
    as_of=date.fromisoformat(args.as_of)
    obj=json.loads(Path(args.input).read_text(encoding='utf-8'))
    items=obj.get('deadlines') if isinstance(obj, dict) else obj
    if not isinstance(items, list): raise SystemExit('input must contain a deadline list')
    rows=[]
    for d in items:
        if not isinstance(d, dict): continue
        due=d.get('due_date') or d.get('date')
        if not due: continue
        due_d=date.fromisoformat(str(due))
        days=(due_d-as_of).days
        rows.append({**d,'due_date':str(due),'days_remaining':days,'status':'overdue' if days<0 else ('due_today' if days==0 else 'open')})
    rows.sort(key=lambda r:(r['days_remaining'], str(r.get('label',''))))
    report={'ok':True,'as_of':args.as_of,'count':len(rows),'overdue':sum(1 for r in rows if r['status']=='overdue'),'items':rows}
    Path(args.out).write_text(json.dumps(report, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
    print(json.dumps({'ok':True,'count':len(rows),'overdue':report['overdue']}, ensure_ascii=False))
    return 0
if __name__=='__main__': raise SystemExit(main())
